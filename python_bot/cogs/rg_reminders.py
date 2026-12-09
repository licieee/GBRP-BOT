import asyncio
import logging

import discord
from discord.ext import commands

from ..config import DEVELOPER_ID, GUILD_ID
from ..presentation import ACCENTS, embed_card
from .rg_photo import DEADLINE_MS, DEADLINE_TEXT, campaign_entry, owner_and_slot, timestamp

log = logging.getLogger(__name__)


def pending_recipients(data, now):
    campaign = data.get("campanhaFotoRG") or {}
    if now >= DEADLINE_MS or campaign.get("encerradoEm"):
        return {}
    sent = campaign.get("lembretesEnviados", {})
    recipients = {}
    for key, row in campaign.get("entries", {}).items():
        if (
            row["status"] in {"aguardando", "negado"}
            and campaign_entry(data, key)
            and sent.get(key) != row["numero"]
        ):
            owner, _ = owner_and_slot(key)
            recipients.setdefault(owner, {})[key] = row["numero"]
    return recipients


def remember_delivery(data, identities):
    campaign = data["campanhaFotoRG"]
    campaign.setdefault("lembretesEnviados", {}).update(identities)


def reminder_card(identities):
    profiles = "\n".join(
        f"• **Personagem {owner_and_slot(key)[1]}** — RG `{number}`"
        for key, number in sorted(identities.items(), key=lambda item: owner_and_slot(item[0])[1])
    )
    card = embed_card(
        section="Identidade civil", title="🪪 Atualização obrigatória da foto do RG",
        colour=ACCENTS["warning"],
        description=(
            "Com a mudança de hospedagem do bot, precisamos que você envie novamente **só a foto do RG**. "
            "Ao atualizar pelo comando, os dados do seu personagem são preservados. "
            "Você não precisa refazer o RG nem criar o personagem de novo."
        ),
    )
    card.add_field(name="📷 Como enviar", value="Use `/atualizar rg` no servidor, escolha o personagem e envie a foto na DM do bot.", inline=False)
    card.add_field(name="RGs aguardando envio", value=profiles, inline=False)
    card.add_field(name="📅 Prazo para aprovação", value=DEADLINE_TEXT, inline=False)
    return card


class RGReminders(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.send_lock = asyncio.Lock()

    @commands.command(name="dm", hidden=True)
    async def remind(self, ctx: commands.Context):
        if ctx.author.id != DEVELOPER_ID or ctx.guild is None or ctx.guild.id != GUILD_ID:
            return
        if self.send_lock.locked():
            return await ctx.reply("Já existe um envio em andamento.", mention_author=False)
        async with self.send_lock:
            state = await self.store.read()
            recipients = pending_recipients(state, timestamp())
            if not recipients:
                return await ctx.reply("Nenhum RG aguardando lembrete na campanha ativa.", mention_author=False)
            progress = await ctx.reply(
                f"Iniciando o envio de lembretes para {len(recipients)} membro(s).",
                mention_author=False,
            )
            delivered = failed = skipped = 0
            for owner in recipients:
                current = await self.store.read()
                identities = pending_recipients(current, timestamp()).get(owner)
                if not identities:
                    skipped += 1
                    continue
                try:
                    user = self.bot.get_user(owner) or await self.bot.fetch_user(owner)
                    if user.bot:
                        skipped += 1
                        continue
                    await user.send(embed=reminder_card(identities), allowed_mentions=discord.AllowedMentions.none())
                except discord.HTTPException as error:
                    failed += 1
                    log.warning("Lembrete de RG não enviado ao usuário %s (Discord %s/%s).", owner, error.status, error.code)
                    continue
                await self.store.update(lambda data: remember_delivery(data, identities))
                delivered += 1
            await progress.edit(
                content=f"Lembretes de RG • enviados: **{delivered}** | falharam: **{failed}** | ignorados: **{skipped}**.",
                allowed_mentions=discord.AllowedMentions.none(),
            )
