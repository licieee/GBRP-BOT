"""Native Discord Components V2 for civil identity and review."""

import discord

from ..config import GUILD_ID, RG_STAFF_ROLES
from ..presentation import ACCENTS, COMMUNITY
from ..runtime_logging import interaction_failure

NO_PINGS = discord.AllowedMentions.none()


def rg_staff(interaction):
    return interaction.guild_id == GUILD_ID and any(
        role.id in RG_STAFF_ROLES for role in getattr(interaction.user, "roles", ())
    )


def detail(value):
    return discord.utils.escape_markdown(" ".join(str(value or "—").split())[:150])


class RGCard(discord.ui.LayoutView):
    def __init__(self, title, *, colour=0x2CC8B2, timeout=None, heading=None):
        super().__init__(timeout=timeout)
        self.container = discord.ui.Container(
            discord.ui.TextDisplay(heading or f"# {title}\n-# Identidade civil • {COMMUNITY}"),
            accent_colour=colour,
        )
        self.add_item(self.container)

    def body(self, value):
        self.container.add_item(discord.ui.Separator())
        self.container.add_item(discord.ui.TextDisplay(value))

    def image(self, url):
        if url:
            self.container.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(url, description="Imagem do RG")))

    def controls(self, *buttons):
        self.container.add_item(discord.ui.ActionRow(*buttons))

    def legacy_controls(self, source):
        buttons = []
        for original in source.children:
            button = discord.ui.Button(label=original.label, style=original.style, custom_id=original.custom_id,
                                       emoji=original.emoji)

            async def dispatch(i, original=original):
                if await source.interaction_check(i):
                    await original.callback(i)

            button.callback = dispatch
            buttons.append(button)
        self.controls(*buttons)

    async def on_error(self, interaction, error, item):
        await interaction_failure(interaction, error, "Identidade civil")


def identity_card(record, owner, slot, title, *, image=None, decision=None, jump_url=None):
    colour = {"Aprovado": ACCENTS["success"], "Negado": ACCENTS["danger"]}.get(decision[0] if decision else None, 0x2CC8B2)
    number = "".join(c for c in str(record.get("numero") or "—") if c.isprintable() and c != "`")[:40]
    heading = (f"### {title}\n"
               f"```ansi\n\x1b[1;36m[IDENTIDADE CIVIL]\x1b[0m  •  {number}\n{COMMUNITY}\n```")
    card = RGCard(title, colour=colour, heading=heading)
    card.body(
        f"## {detail(record.get('nome'))}\n"
        f"👤 <@{owner}> • Personagem **{slot}**\n\n"
        f"🪪 **Nº do RG** `{number}` • 🔢 **CPF RP** {detail(record.get('cpf'))}\n"
        f"📅 **Nascimento** {detail(record.get('nascimento'))} • 🩸 **Tipo sanguíneo** {detail(record.get('sangue'))}\n"
        f"**Gênero** {detail(record.get('genero'))} • **Nacionalidade** {detail(record.get('nacionalidade'))}\n"
        f"**Estado civil** {detail(record.get('estado_civil'))}"
    )
    card.image(image)
    if decision:
        label, staff, reason = decision
        card.body(f"### {label}\n**Responsável** <@{staff}>"
                  + (f"\n**Motivo** {discord.utils.escape_markdown(reason[:500])}" if reason else ""))
    if jump_url:
        card.controls(discord.ui.Button(label="Abrir publicação do RG", url=jump_url, emoji="↗️"))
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


async def edit_card(message, card, *, attachments=None):
    options = {"view": card, "allowed_mentions": NO_PINGS}
    if attachments is not None:
        options["attachments"] = attachments
    if not message.flags.components_v2:
        options.update(content=None, embeds=[])
        options.setdefault("attachments", message.attachments)
    return await message.edit(**options)
