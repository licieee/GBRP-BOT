"""Components V2 presentation for panels with existing Discord controls."""

from copy import copy
from io import BytesIO
from itertools import groupby
import re

import discord

from .runtime_logging import interaction_failure

NO_MENTIONS = discord.AllowedMentions.none()
PANEL_HEADER = re.compile(r"^\x60\x60\x60ansi\n[^\n]+\n[^\n]+\n\x60\x60\x60(?:\n\n)?")
MONEY = re.compile(r"(\*\*)?([+−-]?R\$[ \u00a0\u202f]+\d+(?:\.\d{3})*,\d{2})(\*\*)?")
MARKDOWN_LITERAL = re.compile(r"(`+[^`]*`+|https?://[^\s>]+|\]\([^\n)]*\))")
RULE = re.compile(r"^━{8,}[ \t]*$", re.MULTILINE)


def utf16_length(text):
    return len(text.encode("utf-16-le")) // 2


def visual_money(text):
    def format_value(match):
        opening, amount, closing = match.groups()
        if opening and closing:
            return f"`{amount}`"
        return f"{opening or ''}`{amount}`{closing or ''}"

    return "".join(part if index % 2 else MONEY.sub(format_value, part)
                   for index, part in enumerate(MARKDOWN_LITERAL.split(text)))


class PanelLayout(discord.ui.LayoutView):
    def __init__(self, controls=None):
        super().__init__(timeout=controls.timeout if controls is not None else 300)
        self.controls = controls

    async def interaction_check(self, interaction):
        return self.controls is None or (
            not self.controls.is_finished() and await self.controls.interaction_check(interaction)
        )

    async def on_error(self, interaction, error, item):
        if self.controls is not None:
            await self.controls.on_error(interaction, error, item)
        else:
            await interaction_failure(interaction, error, type(self).__name__)


def control_copy(original):
    if isinstance(original, discord.ui.DynamicItem):
        # The registered dynamic template handles these controls after restarts.
        return copy(original.item)
    item = copy(original)
    item._underlying = copy(original._underlying)
    if isinstance(item, (discord.ui.Select, discord.ui.UserSelect, discord.ui.RoleSelect,
                         discord.ui.MentionableSelect, discord.ui.ChannelSelect)):
        async def select(interaction):
            original._values = item.values
            await original.callback(interaction)

        item.callback = select
    return item


def panel_layout(card, controls=None, *, files=(), notice=None, compact=False):
    view = PanelLayout(controls)
    container = discord.ui.Container(accent_colour=card.colour)
    if notice:
        view.add_item(discord.ui.TextDisplay(notice))
    view.add_item(container)
    title = f"# {card.title}" if card.title else card.author.name
    if title:
        heading = discord.ui.TextDisplay(title)
        if card.thumbnail.url:
            container.add_item(discord.ui.Section(heading, accessory=discord.ui.Thumbnail(card.thumbnail.url)))
        else:
            container.add_item(heading)
    text = PANEL_HEADER.sub("", card.description or "", count=1)
    text = RULE.sub("", text).strip()
    content = []
    if text:
        content.append(text)
    if card.fields:
        for inline, fields in groupby(card.fields, key=lambda field: field.inline):
            if inline:
                content.append("\n".join(f"**{field.name}** • {field.value}" for field in fields))
            else:
                content.extend(f"## {field.name}\n{field.value}" for field in fields)
    if compact:
        content = ["\n\n".join(content)] if content else []
    for block in content:
        if container.children and (block.startswith("## ") or block != text):
            container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay(visual_money(block)))
    if card.image.url:
        container.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(card.image.url)))
    for file in files:
        attachment = f"attachment://{file.filename}"
        if attachment not in {card.image.url, card.thumbnail.url}:
            container.add_item(discord.ui.File(attachment))
    if controls is not None and controls.children:
        container.add_item(discord.ui.Separator())
        ordered = sorted(controls.children, key=lambda item: item._rendered_row or 0)
        for _, row in groupby(ordered, key=lambda item: item._rendered_row or 0):
            container.add_item(discord.ui.ActionRow(*(control_copy(item) for item in row)))
    footer = [card.footer.text, f"<t:{int(card.timestamp.timestamp())}:f>" if card.timestamp else None]
    if any(footer):
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay("-# " + " • ".join(part for part in footer if part)))
    return view


def legacy_panel_fields(message):
    if message is not None and not message.flags.components_v2:
        return {"content": None, "embed": None, "attachments": []}
    return {}


def panel_payload(card, controls=None, *, files=(), notice=None):
    files = list(files)
    try:
        view = panel_layout(card, controls, files=files, notice=notice)
    except ValueError:
        view = panel_layout(card, controls, files=files, notice=notice, compact=True)
    if sum(utf16_length(item.content) for item in view.walk_children() if isinstance(item, discord.ui.TextDisplay)) > 3900:
        text = "\n\n".join([card.title or "", card.description or "",
                               *(f"{field.name}\n{field.value}" for field in card.fields)])
        files.append(discord.File(BytesIO(text.encode("utf-8")), "detalhes-do-painel.txt"))
        short = card.copy()
        short.clear_fields()
        short.description = (card.description or "")[:850] + "\n\nConfira todos os detalhes no arquivo anexo."
        view = panel_layout(short, controls, files=files, notice=notice)
    return view, files


async def send_panel(interaction, card, controls=None, *, edit=False, files=None):
    view, uploads = panel_payload(card, controls, files=files or ())
    options = {"view": view, "allowed_mentions": NO_MENTIONS}
    if interaction.response.is_done():
        if getattr(interaction.response, "type", None) == discord.InteractionResponseType.deferred_message_update:
            options.update(legacy_panel_fields(interaction.message))
        if files is not None or uploads:
            options["attachments"] = uploads
        await interaction.edit_original_response(**options)
    elif edit:
        options.update(legacy_panel_fields(interaction.message))
        if files is not None or uploads:
            options["attachments"] = uploads
        await interaction.response.edit_message(**options)
    else:
        if uploads:
            options["files"] = uploads
        await interaction.response.send_message(ephemeral=True, **options)
