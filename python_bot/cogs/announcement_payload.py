"""Validation and Discord Components V2 rendering for official announcements."""

import io
import re
from urllib.parse import urlsplit

import discord

MAX_BLOCKS = 8
MAX_LINKS = 5
MAX_BANNER_URL = 1900
MAX_BUTTON_URL = 512
MAX_TEXT = 4000
DEFAULT_COLOUR = 0x107D1F
DEFAULT_FOOTER = "Gramado Brasil Roleplay • Fundação"
NO_PINGS = discord.AllowedMentions.none()
MENTION_IN_TEXT = re.compile(r"@(?:everyone|here)\b|<@(?=[!&]?\d+>)", re.IGNORECASE)


class AnnouncementError(Exception):
    pass


def new_spec():
    return dict(title="", body="", blocks=[], links=[], bannerUrl="", color=DEFAULT_COLOUR,
                mention="", footer=DEFAULT_FOOTER)


def validate_url(value, *, https_only=False):
    maximum = MAX_BANNER_URL if https_only else MAX_BUTTON_URL
    schemes = {"https"} if https_only else {"http", "https"}
    try:
        url = urlsplit(value)
        port = url.port
        if (len(value) <= maximum and url.scheme in schemes and url.hostname
                and url.username is None and url.password is None and port != 0
                and not any(c.isspace() or not c.isprintable() or c in "\\<>" for c in value)):
            return value
    except ValueError:
        pass
    protocol = "HTTPS" if https_only else "HTTP(S)"
    raise AnnouncementError(f"Informe uma URL {protocol} válida, sem credenciais e com até {maximum} caracteres.")


def normalize_mention(value):
    value = value.casefold()
    if value in {"", "everyone", "@everyone", "here", "@here"}:
        return value.removeprefix("@")
    wrapped = re.fullmatch(r"<@&([0-9]{15,22})>", value)
    if wrapped:
        return wrapped[1]
    if re.fullmatch(r"[0-9]{15,22}", value):
        return value
    raise AnnouncementError("Use everyone, here ou o ID de um cargo do servidor.")


def mention_text(value):
    if value in {"everyone", "here"}:
        return f"@{value}"
    return f"<@&{value}>" if value else ""


def allowed_mentions(value, preview=False):
    if preview or not value:
        return NO_PINGS
    if value in {"everyone", "here"}:
        return discord.AllowedMentions(everyone=True, roles=False, users=False, replied_user=False)
    return discord.AllowedMentions(everyone=False, roles=[discord.Object(id=int(value))], users=False, replied_user=False)


def neutral_text(value):
    return MENTION_IN_TEXT.sub(lambda match: match[0].replace("@", "@\u200b"), value)


def text_blocks(spec):
    yield neutral_text(f"# {spec['title']}\n{spec['body']}")
    for block in spec["blocks"]:
        yield None if block["type"] == "divider" else neutral_text(f"## {block['title']}\n{block['body']}")
    if spec["footer"]:
        yield neutral_text(f"-# {spec['footer']}")


def validate_spec(spec, *, require_text=False):
    if require_text and (not spec["title"] or not spec["body"]):
        raise AnnouncementError("Preencha o título e o conteúdo primeiro.")
    if len(spec["blocks"]) > MAX_BLOCKS or len(spec["links"]) > MAX_LINKS:
        raise AnnouncementError(f"Use até {MAX_BLOCKS} seções ou divisores e {MAX_LINKS} botões.")
    text = mention_text(spec["mention"]) + "".join(block for block in text_blocks(spec) if block)
    if len(text.encode("utf-16-le")) // 2 > MAX_TEXT:
        raise AnnouncementError(f"O comunicado comporta até {MAX_TEXT} caracteres ao todo. Reduza o texto ou as seções.")


def announcement_payload(spec, media, *, preview=False):
    validate_spec(spec, require_text=True)
    view = discord.ui.LayoutView()
    if spec["mention"]:
        view.add_item(discord.ui.TextDisplay(mention_text(spec["mention"])))
    body = discord.ui.Container(accent_colour=spec["color"])
    view.add_item(body)
    files = []
    banner_url = spec["bannerUrl"]
    if media:
        data, extension = media
        name = "banner" + extension
        files.append(discord.File(io.BytesIO(data), filename=name))
        banner_url = f"attachment://{name}"
    if banner_url:
        body.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(banner_url)))

    parts = list(text_blocks(spec))
    footer = parts.pop() if spec["footer"] else None
    for part in parts:
        body.add_item(discord.ui.Separator() if part is None else discord.ui.TextDisplay(part))
    if spec["links"]:
        body.add_item(discord.ui.ActionRow(*[
            discord.ui.Button(label=link["label"], url=link["url"]) for link in spec["links"]
        ]))
    if footer:
        body.add_item(discord.ui.Separator())
        body.add_item(discord.ui.TextDisplay(footer))
    return dict(view=view, files=files, allowed_mentions=allowed_mentions(spec["mention"], preview))
