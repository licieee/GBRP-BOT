"""Classic civil identity embeds and compatibility with prior publications."""

import discord

from ..config import GUILD_ID, RG_STAFF_ROLES
from ..presentation import ACCENTS, COMMUNITY, embed_card
from ..runtime_logging import LOG, log_discord_failure

NO_PINGS = discord.AllowedMentions.none()


def rg_staff(interaction):
    return interaction.guild_id == GUILD_ID and any(
        role.id in RG_STAFF_ROLES for role in getattr(interaction.user, "roles", ())
    )


def detail(value):
    return discord.utils.escape_markdown(" ".join(str(value or "—").split())[:150])


def panel_embed(title, description=None):
    return embed_card(section="Identidade civil", title=title, description=description)


def identity_card(record, owner, slot, title, *, image=None, decision=None):
    colour = {"Aprovado": ACCENTS["success"], "Negado": ACCENTS["danger"]}.get(
        decision[0] if decision else None, 0x2CC8B2,
    )
    number = "".join(c for c in str(record.get("numero") or "—") if c.isprintable() and c != "`")[:40] or "—"
    header = f"```ansi\n\x1b[1;36m[IDENTIDADE CIVIL]\x1b[0m  •  {number}\n{COMMUNITY}\n```"
    if title:
        header = f"**{title}**\n{header}"
    card = discord.Embed(colour=colour, description=(
        f"{header}\n\n**{detail(record.get('nome'))}**\n👤 <@{owner}> • Personagem {slot}"
    ))
    for name, value in (
        ("🪪 Nº do RG", f"`{number}`"),
        ("🔢 CPF RP", detail(record.get("cpf"))),
        ("📅 Nascimento", detail(record.get("nascimento"))),
        ("Gênero", detail(record.get("genero"))),
        ("Nacionalidade", detail(record.get("nacionalidade"))),
        ("Estado civil", detail(record.get("estado_civil"))),
        ("🩸 Tipo sanguíneo", detail(record.get("sangue"))),
    ):
        card.add_field(name=name, value=value, inline=True)
    if decision:
        label, staff, reason = decision
        card.add_field(name=label, value=f"**Responsável** <@{staff}>"
                       + (f"\n**Motivo** {discord.utils.escape_markdown(reason[:450])[:850]}" if reason else ""),
                       inline=False)
    if image:
        card.set_image(url=image)
    return card


def message_photo(message):
    for component in getattr(message, "components", ()):
        for child in getattr(component, "children", ()):
            if isinstance(child, discord.MediaGalleryComponent) and child.items:
                url = child.items[0].media.url
                if url.startswith("attachment://"):
                    filename = url.removeprefix("attachment://")
                    return next((att.url for att in message.attachments if att.filename == filename), None)
                return url
    if message.embeds and message.embeds[0].image.url:
        return message.embeds[0].image.url
    return message.attachments[0].url if message.attachments else None


def publication_ids(record):
    thread = record.get("thread_id")
    channel = record.get("canal_id")
    message = record.get("msg_id")
    if thread and (str(channel) != str(thread) or not message):
        return thread, thread
    return thread or channel, message


async def update_publication(message, card, *, attachments=None):
    """Edit a classic message or send its replacement in the same channel."""
    if not message.flags.components_v2:
        options = {"attachments": attachments} if attachments is not None else {}
        await message.edit(embed=card, view=None, allowed_mentions=NO_PINGS, **options)
        return message

    files = []
    try:
        for item in message.attachments if attachments is None else attachments:
            if isinstance(item, discord.File):
                files.append(item)
            else:
                files.append(await item.to_file())
                if card.image.url == item.url:
                    card.set_image(url=f"attachment://{item.filename}")
        return await message.channel.send(embed=card, files=files, allowed_mentions=NO_PINGS)
    finally:
        for item in files:
            item.close()


async def link_replacement(message, replacement):
    if replacement.id != message.id:
        with log_discord_failure(LOG, "Não foi possível atualizar o link da publicação anterior do RG."):
            # Discord cannot remove the V2 flag. Keep the old URL as a redirect and remove its controls.
            redirect = discord.ui.LayoutView()
            redirect.add_item(discord.ui.TextDisplay(f"🪪 [Abrir a ficha atual do RG]({replacement.jump_url})"))
            await message.edit(view=redirect, allowed_mentions=NO_PINGS)
