"""Collect links and Discord attachments for an unpublished disciplinary record."""

import asyncio
import re
from dataclasses import dataclass, field
from time import monotonic
from urllib.parse import urlsplit
from uuid import uuid4

import aiohttp
import discord

from ..presentation import embed_card
from ..runtime_logging import LOG, LoggedView
from .discipline_files import EvidenceFile, download_evidence

MAX_PROOFS = 8
INLINE_LINK_LENGTH = 512
MAX_LINK_LENGTH = 2048
DRAFT_SECONDS = 600
URL = re.compile(r"https?://[^\s<>`]+", re.IGNORECASE)
NO_MENTIONS = discord.AllowedMentions.none()


class DisciplineError(Exception):
    pass


def extract_links(text):
    for match in URL.finditer(text):
        url = match[0].rstrip(".,;!")
        while url.endswith(")") and url.count(")") > url.count("("):
            url = url[:-1]
        try:
            parsed = urlsplit(url)
            if (parsed.hostname and not parsed.username and not parsed.password
                    and not any(c.isspace() or not c.isprintable() for c in url)):
                if len(url) > MAX_LINK_LENGTH:
                    raise DisciplineError(
                        f"Cada link pode ter até {MAX_LINK_LENGTH} caracteres. Use um link direto mais curto."
                    )
                yield parsed.scheme + url[len(parsed.scheme):]
        except ValueError:
            continue


def safe_filename(filename):
    # Keep the extension for Discord previews and use a unique prefix for the database key.
    name = re.sub(r"[^A-Za-z0-9_.-]", "_", filename).strip(".") or "anexo"
    stem, dot, extension = name.rpartition(".")
    if dot and len(extension) <= 12:
        name = f"{stem[:36]}.{extension}"
    else:
        name = name[:49]
    return f"{uuid4().hex}_{name}"


def display_filename(saved):
    return saved[33:] if re.match(r"^[0-9a-f]{32}_", saved) else saved


@dataclass
class EvidenceDraft:
    owner: int
    channel: int
    penalty: dict
    expires: float = field(default_factory=lambda: monotonic() + DRAFT_SECONDS)
    reviewing: bool = False
    links: list[str] = field(default_factory=list)
    files: dict[int, EvidenceFile] = field(default_factory=dict)
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class EvidenceInbox:
    def __init__(self, cog):
        self.cog = cog
        self.drafts = {}

    def current(self, draft):
        return self.drafts.get(draft.owner) is draft and draft.expires > monotonic()

    def captures(self, message):
        draft = self.drafts.get(message.author.id)
        return bool(message.guild is None and draft and draft.channel == message.channel.id and self.current(draft))

    def discard(self, draft):
        if self.drafts.get(draft.owner) is draft:
            self.drafts.pop(draft.owner)
        for item in draft.files.values():
            item.data.close()

    def expire(self):
        for draft in list(self.drafts.values()):
            if not self.current(draft) and not draft.lock.locked():
                self.discard(draft)

    async def open(self, interaction, penalty, label):
        self.expire()
        owner = interaction.user
        if owner.id in self.drafts:
            raise DisciplineError("Você já tem uma punição em andamento na DM. Conclua ou cancele antes de iniciar outra.")
        try:
            channel = await owner.create_dm()
            if owner.id in self.drafts:
                raise DisciplineError("Você já tem uma punição em andamento na DM.")
            draft = EvidenceDraft(owner.id, channel.id, {**penalty, "rascunhoDM": uuid4().hex})
            self.drafts[owner.id] = draft
            view = EvidenceView(self, draft, label)
            try:
                await channel.send(embed=view.card(), view=view, allowed_mentions=NO_MENTIONS)
            except BaseException:
                if self.drafts.get(owner.id) is draft:
                    self.drafts.pop(owner.id)
                view.stop()
                raise
        except discord.HTTPException as error:
            LOG.warning("[DISCIPLINA] DM de provas indisponível | responsável=%s | HTTP=%s", owner.id, error.status)
            raise DisciplineError("A DM do bot está indisponível. Habilite mensagens diretas do servidor e tente novamente.") from error

    async def receive(self, message):
        draft = self.drafts.get(message.author.id)
        if not draft or not self.captures(message) or message.author.bot:
            return
        async with draft.lock:
            if not self.current(draft):
                return
            try:
                reply = await self.collect(draft, message)
            except DisciplineError as error:
                reply = str(error)
            except OSError:
                LOG.exception("[DISCIPLINA] Falha no armazenamento temporário da prova.")
                reply = "Não consegui guardar o anexo agora. Tente enviá-lo novamente."
            await message.channel.send(reply, allowed_mentions=NO_MENTIONS)

    async def collect(self, draft, message):
        if draft.reviewing:
            raise DisciplineError("Você está revisando a punição. Clique em **Voltar** para adicionar mais provas.")
        parsed = dict.fromkeys(extract_links(message.content))
        links = [link for link in parsed if link not in draft.links]
        attachments = {item.id: item for item in message.attachments if item.id not in draft.files}
        existing = len(draft.links) + len(draft.files)
        count = len(links) + len(attachments)
        if not count:
            if message.attachments or parsed:
                return "Essas provas já estão no rascunho. Clique em **Revisar provas** quando terminar."
            raise DisciplineError("Envie um link HTTP/HTTPS ou anexe um arquivo nesta DM.")
        if existing + count > MAX_PROOFS:
            raise DisciplineError(f"Limite de {MAX_PROOFS} provas. Restam {MAX_PROOFS - existing} espaços neste rascunho.")
        incoming = {}
        try:
            if attachments:
                timeout = aiohttp.ClientTimeout(total=DRAFT_SECONDS, sock_connect=20, sock_read=45)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    for id_, item in attachments.items():
                        received = await download_evidence(session, item, safe_filename(item.filename))
                        if received is None:
                            LOG.warning("[DISCIPLINA] Prova indisponível na DM | responsável=%s | anexo=%s",
                                        draft.owner, id_)
                            raise DisciplineError("Não consegui baixar um dos anexos. Reenvie o arquivo na DM.")
                        incoming[id_] = received
            if not self.current(draft):
                raise DisciplineError("O prazo deste rascunho terminou. Inicie outra punição pelo painel.")
        except BaseException:
            for item in incoming.values():
                item.data.close()
            raise
        draft.links.extend(links)
        draft.files.update(incoming)
        return (f"📎 Provas recebidas. O rascunho tem **{existing + count}/{MAX_PROOFS}**. "
                "Envie mais provas ou clique em **Revisar provas**.")


class EvidenceView(LoggedView):
    def __init__(self, inbox, draft, label, *, reviewing=False):
        super().__init__(timeout=max(1, draft.expires - monotonic()))
        self.inbox, self.draft, self.label, self.reviewing = inbox, draft, label, reviewing
        if reviewing:
            self.remove_item(self.review)
        else:
            self.remove_item(self.confirm)
            self.remove_item(self.back)

    def card(self):
        draft = self.draft
        penalty = draft.penalty
        if self.reviewing:
            detail = f"**Arquivos:** {len(draft.files)} • **Links:** {len(draft.links)}\n"
            detail += "\n".join(f"• `{display_filename(item.name)}`" for item in draft.files.values())
        else:
            detail = (
                "Envie links, fotos, vídeos, áudios ou documentos nesta conversa. Pode enviar em várias mensagens.\n\n"
                f"Até **{MAX_PROOFS} provas**, nos tamanhos de arquivo aceitos pelo Discord.\n"
                "Você tem **10 minutos** para revisar e confirmar."
            )
        terms = []
        if penalty.get("duracao"):
            terms.append(f"**Duração:** {penalty['duracao']}")
        if penalty["tipo"] == "escrita":
            terms.append(f"**Quantidade:** {penalty['quantidade']}")
        terms = "".join(f"{term}\n" for term in terms)
        card = embed_card(section="Registro disciplinar",
                          title="📋 Revisar publicação" if self.reviewing else "📎 Enviar provas na DM",
                          description=f"**Membro:** <@{penalty['alvo']}>\n**Penalidade:** {self.label}\n"
                                      f"{terms}**Motivo:** {penalty['motivo']}\n\n{detail}")
        if self.reviewing:
            for index, link in enumerate(draft.links, 1):
                value = f"<{link}>" if len(link) <= INLINE_LINK_LENGTH else f"{urlsplit(link).hostname} • Link completo no registro."
                card.add_field(name=f"Link {index}", value=value, inline=False)
        return card

    async def interaction_check(self, interaction):
        if (interaction.guild_id is None and interaction.user.id == self.draft.owner
                and interaction.channel_id == self.draft.channel and self.inbox.current(self.draft)
                and not self.is_finished()):
            return True
        await interaction.response.send_message("Esta coleta de provas está indisponível.")
        return False

    async def change_view(self, interaction, *, reviewing):
        draft = self.draft
        await interaction.response.defer()
        async with draft.lock:
            if self.is_finished() or not self.inbox.current(draft):
                return await interaction.followup.send("Esta coleta de provas está indisponível.")
            if reviewing and not (draft.files or draft.links):
                return await interaction.followup.send("Envie pelo menos uma prova antes de revisar.")
            view = EvidenceView(self.inbox, draft, self.label, reviewing=reviewing)
            await interaction.edit_original_response(embed=view.card(), view=view, allowed_mentions=NO_MENTIONS)
            draft.reviewing = reviewing
            self.stop()

    @discord.ui.button(label="Revisar provas", emoji="📋", style=discord.ButtonStyle.primary)
    async def review(self, interaction, _):
        await self.change_view(interaction, reviewing=True)

    @discord.ui.button(label="Confirmar e publicar", emoji="✅", style=discord.ButtonStyle.success)
    async def confirm(self, interaction, _):
        draft = self.draft
        await interaction.response.defer()
        async with draft.lock:
            if self.is_finished() or not self.inbox.current(draft):
                return await interaction.followup.send("Esta coleta de provas está indisponível.")
            try:
                row, result = await self.inbox.cog.confirm_penalty(
                    draft.owner, draft.penalty, list(draft.files.values()), draft.links,
                )
            except DisciplineError as error:
                return await interaction.followup.send(str(error))
            self.inbox.discard(draft)
            self.stop()
        await interaction.edit_original_response(
            embed=embed_card(section="Registro disciplinar", title="📋 Resultado do registro", protocol=row["id"],
                             description=f"{result}\n**Protocolo:** `{row['id']}`"),
            view=None, allowed_mentions=NO_MENTIONS,
        )

    @discord.ui.button(label="Voltar", emoji="↩️", style=discord.ButtonStyle.secondary)
    async def back(self, interaction, _):
        await self.change_view(interaction, reviewing=False)

    @discord.ui.button(label="Cancelar", style=discord.ButtonStyle.danger)
    async def cancel(self, interaction, _):
        draft = self.draft
        await interaction.response.defer()
        async with draft.lock:
            if self.is_finished() or not self.inbox.current(draft):
                return await interaction.followup.send("Esta coleta de provas está indisponível.")
            self.inbox.discard(draft)
            self.stop()
        await interaction.edit_original_response(embed=embed_card(
            section="Registro disciplinar", title="Coleta cancelada", description="O rascunho foi descartado."
        ), view=None)
