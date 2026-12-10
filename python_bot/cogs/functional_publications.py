"""Publish each functional identity once and maintain its original Discord message."""

import hashlib
import json
import logging

import discord
from discord.ext import commands, tasks

from ..config import FUNCTIONAL_CHANNEL_ID as CHANNEL_ID
from ..config import GUILD_ID
from ..presentation import ACCENTS, embed_card
from .documents import NAMES, document_status, format_date
from .rg_photo import owner_and_slot

log = logging.getLogger(__name__)
FIELDS = ("uid", "rg", "nome", "instituicao", "cargo", "matricula", "em", "validade", "suspensoAte")


def registry(state):
    return state.setdefault("publicacoesFuncionais", {"proximo": 1, "registros": {}})


def reserve_protocols(state):
    index = registry(state)
    documents = state.get("documentos", {})
    pending = [(key, row) for key, row in documents.items()
               if row.get("tipo") == "funcional" and key not in index["registros"]]
    for key, _ in sorted(pending, key=lambda item: (item[1].get("em") or 0, item[0])):
        index["registros"][key] = {"numero": index["proximo"]}
        index["proximo"] += 1


def projection(document, previous=None):
    if not document:
        return {**(previous or {}), "situacao": "arquivado"}
    result = {key: document.get(key) for key in FIELDS}
    result["situacao"] = document_status(document)
    return result


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def publication_title(number):
    return f"FUNCIONAL #{number:04d}"


def footer_marker(document_id):
    return f"Gramado Brasil Roleplay • Registro institucional • {document_id}"


def publication_card(document_id, data, label, title=None):
    situation = data.get("situacao")
    color = {
        "ativo": ACCENTS["success"], "suspenso": ACCENTS["warning"],
        "revogado": ACCENTS["danger"], "vencido": ACCENTS["danger"],
    }.get(situation, ACCENTS["neutral"])
    uid = str(data.get("uid") or "")
    owner, slot = owner_and_slot(uid) if uid.isdecimal() else (None, None)
    card = embed_card(
        section="Registro institucional", title=title or label, protocol=label, colour=color,
        description=f"**{discord.utils.escape_markdown(str(data.get('nome') or '—')[:120])}**"
                    + (f"\nTitular: <@{owner}> • Personagem {slot}" if owner else ""),
    )
    for name, value in (
        ("📌 Situação", f"**{NAMES.get(situation, 'Indisponível').upper()}**"),
        ("🪪 Matrícula", f"`{data.get('matricula') or document_id}`"),
        ("RG", f"`{data.get('rg') or '—'}`"),
        ("🏛️ Instituição", data.get("instituicao")), ("🛡️ Cargo", data.get("cargo")),
        ("📅 Emissão", format_date(data.get("em"))),
        ("⌛ Validade", format_date(data["validade"]) if data.get("validade") else "Vínculo institucional"),
    ):
        card.add_field(name=name, value=str(value or "—")[:250])
    if situation == "suspenso" and data.get("suspensoAte"):
        card.add_field(name="Suspensa até", value=format_date(data["suspensoAte"]))
    return card.set_footer(text=footer_marker(document_id))


class FunctionalPublications(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    async def cog_load(self):
        self.sync_publications.start()

    def cog_unload(self):
        self.sync_publications.cancel()

    async def reconcile(self):
        state = await self.store.read()
        documents = state.get("documentos", {})
        index = state.get("publicacoesFuncionais", {}).get("registros", {})
        if any(row.get("tipo") == "funcional" and key not in index for key, row in documents.items()):
            await self.store.update(reserve_protocols)
            state = await self.store.read()
            documents = state.get("documentos", {})
            index = state["publicacoesFuncionais"]["registros"]
        channel = None
        recovered = None
        for key, reference in index.items():
            data = projection(documents.get(key), reference.get("conteudo"))
            digest = signature(data)
            if reference.get("mensagem") and reference.get("hash") == digest:
                continue
            try:
                label = publication_title(reference["numero"])
                if reference.get("mensagem"):
                    message = await self.get_message(reference)
                    await self.edit_message(message, publication_card(key, data, label, message.embeds[0].title if message.embeds else None))
                else:
                    channel = channel or await self.destination()
                    if reference.get("tentativa"):
                        if recovered is None:
                            recovered = await self.recover_messages(channel)
                        message = recovered.get(footer_marker(key))
                        if message:
                            await self.edit_message(message, publication_card(key, data, label, message.embeds[0].title))
                        else:
                            message = await self.publish(channel, label, publication_card(key, data, label))
                    else:
                        await self.store.update(lambda state: registry(state)["registros"][key].update(tentativa=True))
                        message = await self.publish(channel, label, publication_card(key, data, label))

                def persist(state):
                    registry(state)["registros"][key].update(
                        mensagem=str(message.id), canal=str(message.channel.id), hash=digest, conteudo=data,
                    )

                await self.store.update(persist)
            except Exception:
                log.exception("Falha ao sincronizar a publicação da funcional %s.", key)

    async def destination(self):
        channel = await self.bot.fetch_channel(CHANNEL_ID)
        if not isinstance(channel, (discord.ForumChannel, discord.TextChannel, discord.Thread)) or channel.guild.id != GUILD_ID:
            raise RuntimeError("O canal configurado para as funcionais é inválido.")
        return channel

    async def get_message(self, reference):
        channel = await self.bot.fetch_channel(int(reference["canal"]))
        return await channel.fetch_message(int(reference["mensagem"]))

    async def publish(self, channel, label, card):
        mentions = discord.AllowedMentions.none()
        if isinstance(channel, discord.ForumChannel):
            post = await channel.create_thread(name=label, embed=card, allowed_mentions=mentions)
            return post.message
        return await channel.send(embed=card, allowed_mentions=mentions)

    @staticmethod
    async def edit_message(message, card):
        channel = message.channel
        restore_archive = isinstance(channel, discord.Thread) and channel.archived
        if restore_archive:
            await channel.edit(archived=False)
        try:
            await message.edit(embed=card, allowed_mentions=discord.AllowedMentions.none())
        finally:
            if restore_archive:
                await channel.edit(archived=True)

    async def recover_messages(self, channel):
        """Recover a post created just before a process restart or database write failure."""
        result = {}

        def remember(message):
            if message.author.id == self.bot.user.id and message.embeds:
                marker = message.embeds[0].footer.text
                if marker and marker.startswith("Gramado Brasil Roleplay • Registro institucional • "):
                    result[marker] = message

        if isinstance(channel, discord.ForumChannel):
            async def scan(thread):
                if thread.parent_id != channel.id or not thread.name.startswith("FUNCIONAL #"):
                    return
                try:
                    remember(await thread.fetch_message(thread.id))
                except discord.NotFound:
                    pass

            for thread in await channel.guild.active_threads():
                await scan(thread)
            async for thread in channel.archived_threads(limit=None):
                await scan(thread)
        else:
            async for message in channel.history(limit=None):
                remember(message)
        return result

    @tasks.loop(seconds=60)
    async def sync_publications(self):
        try:
            await self.reconcile()
        except Exception:
            log.exception("Falha na verificação das publicações de funcionais.")

    @sync_publications.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
