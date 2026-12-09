import asyncio
import logging
import re
import time
from collections import defaultdict
from contextlib import suppress
from datetime import datetime
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands, tasks

from ..config import GUILD_ID, SSU_CHANNEL, SSU_PING_ROLE, STAFF_ROLES, VOTE_CHANNEL
from ..presentation import ACCENTS, embed_card, recolour_card
from ..runtime_logging import LOG, log_discord_failure
from ..storage import MySQLStorage, connection_lost

log = logging.getLogger(__name__)
GUILD = discord.Object(id=GUILD_ID)
EMOJIS = ("🥇", "🥈", "🥉")
BRAZAO = "<:Brasao_Gramado:1529637381215490058>"
MENTIONS = discord.AllowedMentions(everyone=False, users=False, roles=[discord.Object(id=SSU_PING_ROLE)])
PING = f"<@&{SSU_PING_ROLE}>"


class VoteError(Exception):
    pass


def parse_hours(raw: str | None) -> list[str] | None:
    if not raw:
        return ["13:00", "17:30", "18:30"]
    result = []
    for choice in re.split(r"[,\s]+", raw.strip()):
        parsed = re.fullmatch(r"([0-9]{1,2})(?:[:hH]([0-9]{2})?)?", choice)
        if not parsed:
            return None
        hours, minutes = int(parsed[1]), int(parsed[2] or "0")
        if hours > 23 or minutes > 59:
            return None
        text = f"{hours:02}:{minutes:02}"
        if text not in result:
            result.append(text)
    return result if len(result) <= 3 else None


def online_message(on: bool) -> str:
    if on:
        return (
            f"# {BRAZAO} SERVIDOR ATIVO {BRAZAO}\n"
            "<:Check:1576131396093878292> **Gramado Brasil Roleplay ONLINE!** 🇧🇷\n"
            "> 🎮 O servidor já está disponível para todos\n"
            "> os jogadores. Prepare seu personagem, entre\n"
            "> na cidade e venha viver novas experiências no\n"
            "> roleplay! 🔥\n"
            f"🔑 **Código** `RPGB`\n\n🔔 ||{PING}||"
        )
    return (
        f"# {BRAZAO} SERVIDOR DESATIVADO {BRAZAO}\n\n"
        "<:X_:1576131414544486481> **Gramado Brasil Roleplay OFFLINE!** 🇧🇷\n"
        "> 🎮 O servidor foi encerrado temporariamente.\n"
        "> Agradecemos a todos que participaram e em\n"
        "> breve estaremos de volta com novas experiências\n"
        "> no roleplay! 🔥\n"
        f"📌 **Fique atento aos próximos avisos.**\n\n🔔 {PING}"
    )


def vote_embed(choices: list[str], ends_at: int) -> discord.Embed:
    lines = "\n".join(f"{emoji}・{choice}" for emoji, choice in zip(EMOJIS, choices))
    local = datetime.fromtimestamp(ends_at, ZoneInfo("America/Sao_Paulo"))
    card = embed_card(section="Servidor e votação", colour=0x5865F2, description=(
        f"# {BRAZAO} VOTAÇÃO SSU {BRAZAO}\n\n"
        "📌・A próxima abertura do servidor já está sendo organizada, e queremos que a comunidade "
        "defina um horário em que permita a participação de todos vocês. Sua votação é essencial!\n\n"
        f"**__Escolha apenas 1 (uma) das opções abaixo!__**\n\n{lines}\n\n"
        "🩵・Contamos com a colaboração de todos para garantirmos uma ótima SSU.\n\n"
        "🔑 **Código** `RPGB`"
    ))
    return card.set_footer(text=f"Votação aberta até as {local:%H:%M}")


def tally(choices: list[str], ballots) -> tuple[list[int], int]:
    counts = [0] * len(choices)
    duplicates = 0
    for ballot in ballots:
        if len(ballot) > 1:
            duplicates += 1
        elif ballot:
            counts[next(iter(ballot))] += 1
    return counts, duplicates


class SSU(commands.Cog):
    ssu = app_commands.Group(
        name="ssu", description="Liga ou fecha SSU", guild_ids=[GUILD_ID],
        default_permissions=discord.Permissions.none(),
    )
    votacao = app_commands.Group(
        name="votacao", description="Votação do horário SSU", guild_ids=[GUILD_ID],
        default_permissions=discord.Permissions.none(),
    )

    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self._announce_lock = asyncio.Lock()
        self._vote_lock = asyncio.Lock()
        self._reaction_lock = asyncio.Lock()
        self._retry = {}

    async def cog_load(self):
        self.scheduled.start()

    def cog_unload(self):
        self.scheduled.cancel()

    @staticmethod
    async def staff_command(interaction):
        allowed = (
            interaction.guild_id == GUILD_ID and isinstance(interaction.user, discord.Member)
            and any(role.id in STAFF_ROLES for role in interaction.user.roles)
        )
        if allowed:
            await interaction.response.defer(ephemeral=True)
        else:
            await interaction.response.send_message("Só a staff pode usar este recurso.", ephemeral=True)
        return allowed

    async def channel(self, channel_id: int):
        channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
        if not isinstance(channel, discord.TextChannel) or channel.guild.id != GUILD_ID:
            raise VoteError("Canal SSU indisponível.")
        return channel

    async def switch(self, on: bool) -> bool:
        async with self._announce_lock:
            next_status = "on" if on else "off"
            current = (await self.store.read()).get("ssu", {})
            channel = await self.channel(SSU_CHANNEL)
            if current.get("estado") == next_status and current.get("mensagem_id"):
                try:
                    await channel.fetch_message(int(current["mensagem_id"]))
                except discord.NotFound:
                    log.info("Aviso SSU anterior removido. Publicando o estado %s novamente.", next_status)
                else:
                    return False
            lines = online_message(on).splitlines()[1:]
            card = embed_card(
                section="Servidor e votação", title="📡 Servidor ativo" if on else "📡 Servidor desativado",
                description="\n".join(line for line in lines if not line.startswith("🔔")).strip(),
                colour=0x25AA78 if on else 0xEF5757,
            )
            card.add_field(name="Situação", value="🟢 Online" if on else "🔴 Offline")
            message = await channel.send(content=PING, embed=card, allowed_mentions=MENTIONS)

            def remember(state):
                saved = state.setdefault("ssu", {})
                previous = saved.get("mensagem_id")
                old = saved.setdefault("antigos", [])
                if previous and previous not in old:
                    old.append(previous)
                saved.update(estado=next_status, mensagem_id=str(message.id))

            try:
                await self.store.update(remember)
            except Exception as error:
                saved = {}
                if connection_lost(error):
                    # The server may have committed before the connection failed.
                    try:
                        saved = (await self.store.read()).get("ssu", {})
                    except Exception:
                        log.exception("Falha ao confirmar a gravação do aviso SSU %s.", message.id)
                        raise error
                if str(saved.get("mensagem_id")) != str(message.id):
                    with log_discord_failure(LOG, "Falha ao remover aviso SSU que não foi salvo."):
                        await message.delete()
                    raise
            try:
                await self.clear_announcements()
            except Exception:
                log.exception("Aviso SSU publicado. A limpeza será retomada pelo agendador.")
            return True

    async def clear_announcements(self):
        if self._retry.get("clear", 0) > time.monotonic():
            return
        past = (await self.store.read()).get("ssu", {}).get("antigos", [])
        if not past:
            return
        channel = await self.channel(SSU_CHANNEL)
        for message_id in past:
            try:
                with suppress(discord.NotFound):
                    await channel.get_partial_message(int(message_id)).delete()
            except discord.HTTPException:
                self._retry["clear"] = time.monotonic() + 300
                log.warning("Falha ao limpar aviso SSU.", exc_info=True)
                continue

            def forget(state):
                state["ssu"]["antigos"] = [item for item in state["ssu"]["antigos"] if item != message_id]

            await self.store.update(forget)

    async def current_vote(self):
        return (await self.store.read()).get("votacao", {}).get("atual")

    async def open_vote(self, choices: list[str]):
        async with self._vote_lock:
            if await self.current_vote():
                raise VoteError("Já existe votação aberta. Use `/votacao cancelar`.")
            end = int(time.time()) + 1800
            channel = await self.channel(VOTE_CHANNEL)
            message = await channel.send(f"🔔 {PING}", embed=vote_embed(choices, end), allowed_mentions=MENTIONS)

            def save(state):
                state.setdefault("votacao", {})["atual"] = {
                    "mensagem_id": str(message.id), "origem": "manual", "opcoes": choices, "encerra_em": end,
                }

            try:
                await self.store.update(save)
            except Exception:
                with log_discord_failure(LOG, "Falha em operação secundária de Servidor e votação."):
                    await message.delete()
                raise
            for emoji in EMOJIS[:len(choices)]:
                with log_discord_failure(LOG, "Falha em operação secundária de Servidor e votação."):
                    await message.add_reaction(emoji)

    async def clear_vote(self, vote):
        def clear(state):
            current = state["votacao"].get("atual")
            if current and current["mensagem_id"] == vote["mensagem_id"]:
                state["votacao"]["atual"] = None
        await self.store.update(clear)

    async def existing_result(self, channel, message_id):
        async for message in channel.history(limit=10000, after=discord.Object(id=int(message_id))):
            if message.author.id == self.bot.user.id and any(
                embed.footer.text == f"Votação ID: {message_id}" for embed in message.embeds
            ):
                return True
        return False

    async def close_vote(self, cancel: bool = False):
        async with self._vote_lock:
            vote = await self.current_vote()
            if not vote:
                return False
            channel = await self.channel(VOTE_CHANNEL)
            message_id = vote["mensagem_id"]
            if vote.get("resultado_id") or await self.existing_result(channel, message_id):
                if cancel:
                    raise VoteError("Resultado já publicado; não pode cancelar.")
                await self.clear_vote(vote)
                return True
            try:
                message = await channel.fetch_message(int(message_id))
            except discord.NotFound:
                await self.clear_vote(vote)
                return True
            if cancel:
                with suppress(discord.NotFound):
                    await message.delete()
                await self.clear_vote(vote)
                return True
            await self.publish_result(channel, message, vote)
            await self.clear_vote(vote)
            return True

    async def publish_result(self, channel, message, vote):
        choices = vote["opcoes"]
        emojis = EMOJIS[:len(choices)]
        ballots = defaultdict(set)
        for reaction in message.reactions:
            emoji = str(reaction.emoji)
            if emoji in emojis:
                async for user in reaction.users(limit=10000):
                    if not user.bot:
                        ballots[user.id].add(emojis.index(emoji))
        votes, duplicates = tally(choices, ballots.values())
        maximum = max(votes, default=0)
        winners = [choice for choice, count in zip(choices, votes) if count == maximum]
        if maximum == 0:
            summary = "Ninguém votou, portanto o SSU **não será aberto** por esta votação."
        elif len(winners) > 1:
            summary = "⚖️ **Empate** entre " + ", ".join(winners) + ". A staff deve decidir e usar **/ssu on**."
        else:
            summary = f"🏆 Horário vencedor: **{winners[0]}**. A staff pode ligar o SSU usando **/ssu on**."
        if duplicates:
            summary += f"\n⚠️ {duplicates} pessoa(s) votaram em mais de uma opção e foram ignoradas."
        lines = "\n".join(f"{emoji}・{choice} — **{count}** voto(s)" for emoji, choice, count in zip(emojis, choices, votes))
        result = embed_card(section="Servidor e votação", title="📊 Resultado da votação", colour=0xFFCC33, description=lines + "\n\n" + summary)
        result.set_footer(text=f"Votação ID: {vote['mensagem_id']}")
        if message.embeds:
            with log_discord_failure(LOG, "Falha em operação secundária de Servidor e votação."):
                ended = recolour_card(message.embeds[0], section="Servidor e votação", colour=ACCENTS["neutral"])
                await message.edit(embed=ended.set_footer(text="Votação encerrada"))
        posted = await channel.send(embed=result, allowed_mentions=discord.AllowedMentions.none())
        await self.store.update(lambda state: state["votacao"]["atual"].update(resultado_id=str(posted.id)))

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload):
        if payload.guild_id != GUILD_ID or payload.channel_id != VOTE_CHANNEL or not payload.member or payload.member.bot:
            return
        async with self._reaction_lock:
            vote = await self.current_vote()
            if not vote or str(payload.message_id) != str(vote["mensagem_id"]):
                return
            channel = await self.channel(VOTE_CHANNEL)
            valid = EMOJIS[:len(vote["opcoes"])]
            pick = str(payload.emoji)
            old = [emoji for emoji in valid if emoji != pick] if pick in valid else [payload.emoji]
            message = channel.get_partial_message(payload.message_id)
            for emoji in old:
                with log_discord_failure(LOG, "Falha em operação secundária de Servidor e votação."):
                    await message.remove_reaction(emoji, payload.member)

    @ssu.command(name="on", description="Liga o SSU")
    async def on(self, interaction: discord.Interaction):
        await self.change_status(interaction, True)

    @ssu.command(name="off", description="Fecha o SSU")
    async def off(self, interaction: discord.Interaction):
        await self.change_status(interaction, False)

    async def change_status(self, interaction, on):
        if not await self.staff_command(interaction):
            return
        status = "ligado" if on else "fechado"
        try:
            changed = await self.switch(on)
            text = f"SSU {status}!" if changed else f"SSU já estava {status}."
        except VoteError as error:
            log.warning("Canal indisponível para /ssu %s.", "on" if on else "off", exc_info=True)
            text = str(error)
        except Exception as error:
            if not connection_lost(error):
                raise
            log.exception("Falha de conexão com o MySQL durante /ssu %s.", "on" if on else "off")
            text = "O MySQL está indisponível. Tente mudar o status do SSU novamente em instantes."
        await interaction.edit_original_response(content=text)

    @votacao.command(name="manual", description="Abre votação manual")
    @app_commands.describe(horarios="Ex: 13:00 17:30 18:30")
    async def manual(self, interaction: discord.Interaction, horarios: str | None = None):
        if not await self.staff_command(interaction):
            return
        choices = parse_hours(horarios)
        if not choices:
            await interaction.edit_original_response(content="Horários inválidos. Exemplo: `13:00 17:30 18:30`.")
            return
        try:
            await self.open_vote(choices)
            text = "Votação aberta por 30 minutos. O SSU será ligado manualmente."
        except VoteError as error:
            text = str(error)
        await interaction.edit_original_response(content=text)

    @votacao.command(name="cancelar", description="Cancela a votação atual")
    async def cancelar(self, interaction: discord.Interaction):
        if not await self.staff_command(interaction):
            return
        try:
            canceled = await self.close_vote(cancel=True)
            text = "Votação cancelada." if canceled else "Não havia votação aberta."
        except VoteError as error:
            text = str(error)
        await interaction.edit_original_response(content=text)

    @tasks.loop(seconds=30)
    async def scheduled(self):
        for key, operation in (("vote", self.close_due), ("clear", self.clear_announcements)):
            if self._retry.get(key, 0) > time.monotonic():
                continue
            try:
                await operation()
            except Exception:
                self._retry[key] = time.monotonic() + 300
                log.exception("Falha no agendador SSU.")

    async def close_due(self):
        vote = await self.current_vote()
        if vote and time.time() >= vote["encerra_em"]:
            await self.close_vote()

    @scheduled.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
