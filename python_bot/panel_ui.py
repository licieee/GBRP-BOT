"""Components V2 presentation for panels with existing Discord controls."""

from copy import copy
from io import BytesIO
from itertools import groupby
import re

import discord

from .runtime_logging import interaction_failure

NO_MENTIONS = discord.AllowedMentions.none()
PANEL_HEADER = re.compile(r"^\x60\x60\x60ansi\n([^\n]+)\n[^\n]+\n\x60\x60\x60(?:\n\n)?")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def panel_intro(text):
    header = PANEL_HEADER.match(text)
    if header is None:
        return "", text
    label = ANSI.sub("", header[1]).replace("[", "").replace("]", "")
    return f"-# ◆ {label}", text[header.end():]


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


def panel_layout(card, controls=None, *, files=(), notice=None):
    view = PanelLayout(controls)
    container = discord.ui.Container(accent_colour=card.colour)
    view.add_item(container)
    if notice:
        container.add_item(discord.ui.TextDisplay(notice))
    title = f"# {card.title}" if card.title else card.author.name
    if title:
        heading = discord.ui.TextDisplay(title)
        if card.thumbnail.url:
            container.add_item(discord.ui.Section(heading, accessory=discord.ui.Thumbnail(card.thumbnail.url)))
        else:
            container.add_item(heading)
    label, text = panel_intro(card.description or "")
    if label:
        container.add_item(discord.ui.TextDisplay(label))
    if text:
        container.add_item(discord.ui.TextDisplay(text))
    if card.fields:
        container.add_item(discord.ui.Separator())
        for inline, fields in groupby(card.fields, key=lambda field: field.inline and "\n" not in field.value):
            separator = " · " if inline else "\n"
            blocks = [f"**{field.name}**{separator}{field.value}" for field in fields]
            container.add_item(discord.ui.TextDisplay(("\n" if inline else "\n\n").join(blocks)))
    if card.image.url:
        container.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(card.image.url)))
    for file in files:
        attachment = f"attachment://{file.filename}"
        if attachment not in {card.image.url, card.thumbnail.url}:
            container.add_item(discord.ui.File(attachment))
    footer = [card.footer.text, f"<t:{int(card.timestamp.timestamp())}:f>" if card.timestamp else None]
    if any(footer):
        container.add_item(discord.ui.TextDisplay("-# " + " • ".join(part for part in footer if part)))
    if controls is not None and controls.children:
        actions = discord.ui.Container(
            discord.ui.TextDisplay("### Controles do painel"),
            accent_colour=card.colour,
        )
        view.add_item(actions)
        ordered = sorted(controls.children, key=lambda item: item._rendered_row or 0)
        for _, row in groupby(ordered, key=lambda item: item._rendered_row or 0):
            actions.add_item(discord.ui.ActionRow(*(control_copy(item) for item in row)))
    return view


def legacy_panel_fields(message):
    if message is not None and not message.flags.components_v2:
        return {"content": None, "embed": None, "attachments": []}
    return {}


def panel_payload(card, controls=None, *, files=(), notice=None):
    files = list(files)
    view = panel_layout(card, controls, files=files, notice=notice)
    if view.content_length() > 3900:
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
