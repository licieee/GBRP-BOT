"""Visual language for GBRP Discord embeds."""

import re
from colorsys import rgb_to_hsv
from datetime import datetime

import discord

COMMUNITY = "Gramado Brasil Roleplay"
COLORS = {
    "Identidade civil": 0x2CC8B2,
    "Registro institucional": 0x4DA8F5,
    "Registro disciplinar": 0xF06469,
    "Registro policial": 0x5897FA,
    "Whitelist": 0x35C891,
    "Servidor e votação": 0x9482F5,
    "Banrisul RP": 0x34BC79,
    "Empresas RP": 0x35B6D7,
    "Facções RP": 0xCB70B0,
    "Cassino RP": 0xEAB34F,
    "Judiciário": 0xB194F5,
    "Administração": 0xEDB858,
    "Comunicado oficial": 0x56ACF7,
    "Central de atendimento": 0x3ABDF1,
}
ACCENTS = {
    "success": 0x33C48B,
    "warning": 0xF1BA54,
    "danger": 0xF06469,
    "neutral": 0x8296B0,
}
DEFAULT_COLOUR = 0x56ACF7
DESCRIPTION_LIMIT = 4096


def _accent(section, colour):
    if colour is None:
        return COLORS.get(section, DEFAULT_COLOUR)
    if isinstance(colour, discord.Colour):
        colour = colour.value
    return colour or COLORS.get(section, DEFAULT_COLOUR)


def _ansi_colour(colour):
    rgb = discord.Colour(colour).to_rgb()
    hue, saturation, brightness = rgb_to_hsv(*(channel / 255 for channel in rgb))
    hue *= 360
    if saturation < 0.25 or brightness < 0.25:
        return 37
    for upper_bound, ansi in ((18, 31), (70, 33), (165, 32), (203, 36), (252, 34), (327, 35)):
        if hue < upper_bound:
            return ansi
    return 31


def _header_value(value, limit):
    return "".join(char if char.isprintable() and char != "`" else " " for char in str(value)).strip()[:limit]


def _description(section, colour, body=None, protocol=None):
    label = _header_value(section, 70).upper()
    reference = f"  •  {_header_value(protocol, 100)}" if protocol else ""
    header = f"```ansi\n\x1b[1;{_ansi_colour(colour)}m[{label}]\x1b[0m{reference}\n{COMMUNITY}\n```"
    if not body:
        return header
    budget = DESCRIPTION_LIMIT - len(header) - 2
    return f"{header}\n\n{body[:budget]}"


def embed_card(
    *,
    section: str,
    title: str | None = None,
    description: str | None = None,
    colour: int | discord.Colour | None = None,
    protocol: str | None = None,
    timestamp: datetime | None = None,
    thumbnail: str | None = None,
) -> discord.Embed:
    """Use a matching header and side stripe, with plain-text labels alongside colour."""
    accent = _accent(section, colour)
    card = discord.Embed(
        title=(title or section)[:256], description=_description(section, accent, description, protocol),
        colour=accent, timestamp=timestamp,
    )
    if thumbnail:
        card.set_thumbnail(url=thumbnail)
    return card.set_footer(text=f"{COMMUNITY} • {section}")


def recolour_card(card: discord.Embed, *, section: str, colour: int, protocol: str | None = None) -> discord.Embed:
    """Retain fields, media and footer when a published record changes state."""
    updated = card.copy()
    body = updated.description or ""
    # Remove only the GBRP header. Legacy content may start with other code blocks.
    header = re.match(r"```(?:ansi|ini)\n[^\n]+\n" + re.escape(COMMUNITY) + r"\n```(?:\n\n)?", body)
    if header:
        body = body[header.end():]
    accent = _accent(section, colour)
    updated.colour = accent
    updated.description = _description(section, accent, body, protocol)
    return updated


def display_time(value: int | float | None, *, milliseconds: bool = True) -> str:
    if not value:
        return "—"
    epoch = int(value // 1000 if milliseconds else value)
    return f"<t:{epoch}:f>"
