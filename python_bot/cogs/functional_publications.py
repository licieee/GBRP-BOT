"""Publish institutional records and maintain their original Discord posts."""

import hashlib
import json
import logging
import re
import unicodedata

import discord
from discord.ext import commands, tasks

from ..config import FUNCTIONAL_CHANNEL_ID as CHANNEL_ID
from ..config import GUILD_ID, PERMIT_FORUM_ID
from ..presentation import ACCENTS, embed_card
from .document_dashboard import forum_post_options
from .documents import NAMES, document_status, format_date, permit_models_text
from .rg_photo import owner_and_slot, timestamp

log = logging.getLogger(__name__)
BATCH_SIZE = 12
RETRY_MS = 300_000
FIELDS = ("uid", "rg", "nome", "instituicao", "cargo", "matricula", "em", "validade", "suspensoAte")


def registry_key(kind):
    return "publicacoesFuncionais" if kind == "funcional" else "publicacoesPortes"


def registry(state, kind="funcional"):
    return state.setdefault(registry_key(kind), {"proximo": 1, "registros": {}})


def reserve_protocols(state, kind="funcional"):
    index = registry(state, kind)
    documents = state.get("documentos", {})
    pending = [(key, row) for key, row in documents.items()
               if row.get("tipo") == kind and key not in index["registros"]]
    for key, _ in sorted(pending, key=lambda item: (item[1].get("em") or 0, item[0])):
        if kind == "funcional":
            index["registros"][key] = {"numero": index["proximo"]}
            index["proximo"] += 1
        else:
            index["registros"][key] = {}


def projection(document, previous=None, profiles=None):
    if not document:
        return {**(previous or {}), "situacao": "arquivado"}
    result = {key: document.get(key) for key in FIELDS}
    rg = (profiles or {}).get(str(document.get("uid")))
    if rg and rg.get("numero") and str(rg["numero"]) == str(document.get("rg")):
        result["nome"] = rg.get("nome") or rg.get("nome_completo") or result["nome"]
    result["situacao"] = document_status(document)
    if document.get("tipo") == "porte" and permit_models_text(document):
        result["armas"] = document["armas"]
    return result


def signature(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def publication_title(number):
    return f"FUNCIONAL #{number:04d}"


def footer_marker(document_id, kind="funcional"):
    section = "Registro institucional" if kind == "funcional" else "Registro de porte RP"
    return f"Gramado Brasil Roleplay • {section} • {document_id}"


def embed_marker(embed, kind):
    prefix = footer_marker("", kind)
    marker = embed.footer.text or ""
    if marker.startswith(prefix):
        return marker
    if kind != "porte":
        return None
    title = embed.title or ""
    if "porte" not in title.casefold():
        return None
    legacy_prefix = footer_marker("")
    if marker.startswith(legacy_prefix):
        return prefix + marker.removeprefix(legacy_prefix)
    if match := re.search(r"\bPORTE-[A-Z0-9]{4,40}\b", title, re.IGNORECASE):
        return footer_marker(match[0].upper(), kind)
    return None


def character_title(name):
    plain = "".join(" " if unicodedata.category(c) == "Cc" else c for c in str(name or ""))
    # Forum thread names are limited to 100 UTF-16 code units by Discord.
    return " ".join(plain.split()).encode("utf-16-le")[:200].decode("utf-16-le", errors="ignore").rstrip()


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


def permit_card(document_id, data, title=None):
    situation = data.get("situacao")
    color = {
        "ativo": ACCENTS["success"], "suspenso": ACCENTS["warning"],
        "revogado": ACCENTS["danger"], "vencido": ACCENTS["danger"],
    }.get(situation, ACCENTS["neutral"])
    card = embed_card(section="Registro institucional", title=title or f"📋 PORTE DE ARMA RP • {document_id}",
                      protocol=document_id, colour=color,
                      description=f"**Titular RP:** {discord.utils.escape_markdown(character_title(data.get('nome')))}")
    for label, value in (
        ("📌 Situação", f"**{NAMES.get(situation, 'Indisponível').upper()}**"),
        ("📅 Emissão", format_date(data.get("em"))),
        ("⌛ Validade", format_date(data.get("validade"))),
    ):
        card.add_field(name=label, value=value)
    if models := permit_models_text(data):
        card.add_field(name="Modelos autorizados no RP", value=models, inline=False)
    if situation == "suspenso" and data.get("suspensoAte"):
        card.add_field(name="Suspenso até", value=format_date(data["suspensoAte"]))
    return card.set_footer(text=footer_marker(document_id, "porte"))


class FunctionalPublications(commands.Cog):
    def __init__(self, bot, store):
        self.bot, self.store = bot, store

    async def cog_load(self):
        self.sync_publications.start()

    def cog_unload(self):
        self.sync_publications.cancel()

    async def reconcile(self, kind="funcional"):
        state = await self.store.read()
        documents = state.get("documentos", {})
        index = state.get(registry_key(kind), {})
        if any(row.get("tipo") == kind and key not in index.get("registros", {}) for key, row in documents.items()):
            await self.store.update(lambda data: reserve_protocols(data, kind))
            state = await self.store.read()
            documents = state.get("documentos", {})
            index = state[registry_key(kind)]
        references = index.get("registros", {})
        channel = None
        recovered = {}
        unbound = [key for key, ref in references.items() if not ref.get("mensagem")]
        if unbound and not index.get("forumVerificado"):
            channel = await self.destination() if kind == "funcional" else await self.permit_destination()
            recovered = await self.recover_messages(channel, kind) if kind == "porte" else await self.recover_messages(channel)

            def bind_existing(data):
                index = registry(data, kind)
                for key in unbound:
                    if post := recovered.get(footer_marker(key, kind)):
                        ref = index["registros"][key]
                        ref.update(mensagem=str(post.id), canal=str(post.channel.id))
                index["forumVerificado"] = True

            await self.store.update(bind_existing)
            for key in unbound:
                if post := recovered.get(footer_marker(key, kind)):
                    references[key].update(mensagem=str(post.id), canal=str(post.channel.id))

        scanned = channel is not None
        count = 0
        for key, reference in references.items():
            if reference.get("tentarApos", 0) > timestamp():
                continue
            data = projection(documents.get(key), reference.get("conteudo"), state.get("rgs", {}))
            name = character_title(data.get("nome"))
            digest = signature(data)
            if reference.get("mensagem") and reference.get("hash") == digest and reference.get("nomeTopico") == name:
                continue
            if count >= BATCH_SIZE:
                break
            count += 1
            try:
                if not name:
                    raise ValueError("Registro não tem nome de personagem.")
                label = publication_title(reference["numero"]) if kind == "funcional" else key
                marker = footer_marker(key, kind)
                message = recovered.get(marker)
                if message is None and reference.get("mensagem"):
                    try:
                        message = await self.get_message(reference)
                    except discord.NotFound:
                        pass
                if message is None:
                    if channel is None:
                        channel = await self.destination() if kind == "funcional" else await self.permit_destination()
                    if not scanned and (reference.get("tentativa") or reference.get("mensagem")):
                        recovered = await self.recover_messages(channel, kind) if kind == "porte" else await self.recover_messages(channel)
                        scanned = True
                    message = recovered.get(marker)
                existing_title = message.embeds[0].title if message is not None and message.embeds else None
                card = (publication_card(key, data, label, existing_title) if kind == "funcional"
                        else permit_card(key, data, existing_title))
                if message is None:
                    await self.store.update(lambda state: registry(state, kind)["registros"][key].update(tentativa=True))
                    message = await self.publish(channel, name, card)
                else:
                    await self.edit_message(message, card, thread_name=name, kind=kind,
                                            update_card=not reference.get("mensagem") or reference.get("hash") != digest)

                def persist(state):
                    registry(state, kind)["registros"][key].update(
                        mensagem=str(message.id), canal=str(message.channel.id), hash=digest, conteudo=data,
                        nomeTopico=name, tentarApos=0,
                    )

                await self.store.update(persist)
            except Exception:
                log.exception("Falha ao sincronizar a publicação de %s %s.", kind, key)
                await self.store.update(lambda state: registry(state, kind)["registros"][key].update(tentarApos=timestamp() + RETRY_MS))

    async def destination(self):
        channel = await self.bot.fetch_channel(CHANNEL_ID)
        if not isinstance(channel, (discord.ForumChannel, discord.TextChannel, discord.Thread)) or channel.guild.id != GUILD_ID:
            raise RuntimeError("O canal configurado para as funcionais é inválido.")
        return channel

    async def permit_destination(self):
        channel = await self.bot.fetch_channel(PERMIT_FORUM_ID)
        if not isinstance(channel, discord.ForumChannel) or channel.guild.id != GUILD_ID:
            raise RuntimeError("O fórum configurado para registros de porte está indisponível.")
        return channel

    async def get_message(self, reference):
        channel = await self.bot.fetch_channel(int(reference["canal"]))
        return await channel.fetch_message(int(reference["mensagem"]))

    async def publish(self, channel, name, card):
        mentions = discord.AllowedMentions.none()
        if isinstance(channel, discord.ForumChannel):
            keyword = "porte" if channel.id == PERMIT_FORUM_ID else "funcional"
            post = await channel.create_thread(name=name, embed=card, allowed_mentions=mentions,
                                               **forum_post_options(channel, keyword, "registro"))
            return post.message
        return await channel.send(embed=card, allowed_mentions=mentions)

    async def edit_message(self, message, card, *, thread_name, kind="funcional", update_card=True):
        channel = message.channel
        in_thread = isinstance(channel, discord.Thread)
        # Only rename dedicated forum topics, never a shared channel with an institutional message.
        rename = (in_thread and message.id == channel.id and channel.name != thread_name
                  and message.author.id == self.bot.user.id
                  and channel.guild.id == GUILD_ID
                  and any(embed_marker(embed, kind) == card.footer.text for embed in message.embeds))
        if not rename and not update_card:
            return
        restore_archive = in_thread and channel.archived
        if restore_archive:
            await channel.edit(archived=False)
        try:
            if rename:
                await channel.edit(name=thread_name)
            if update_card:
                await message.edit(embed=card, allowed_mentions=discord.AllowedMentions.none())
        finally:
            if restore_archive:
                await channel.edit(archived=True)

    async def recover_messages(self, channel, kind="funcional"):
        """Recover a post created just before a process restart or database write failure."""
        result = {}
        def remember(message):
            if message.author.id == self.bot.user.id:
                for embed in message.embeds:
                    if marker := embed_marker(embed, kind):
                        result[marker] = message
                        break

        if isinstance(channel, discord.ForumChannel):
            async def scan(thread):
                if thread.parent_id != channel.id:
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
        for kind in ("funcional", "porte"):
            try:
                await self.reconcile(kind)
            except Exception:
                log.exception("Falha na verificação das publicações de %s.", kind)

    @sync_publications.before_loop
    async def wait_for_discord(self):
        await self.bot.wait_until_ready()
