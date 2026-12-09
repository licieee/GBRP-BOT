"""Visual language for GBRP Discord embeds."""

import re
from datetime import datetime

import discord

COMMUNITY = "Gramado Brasil Roleplay"
COLORS = {
    "Identidade civil": 0x18A898, "Registro institucional": 0x3D7BC4,
    "Registro disciplinar": 0xEF5757, "Registro policial": 0x397AC4,
    "Whitelist": 0x289F83, "Servidor e votação": 0x7868DA,
    "Banrisul RP": 0x23A66F, "Judiciário": 0x9672D2, "Administração": 0xEAAD51,
    "Comunicado oficial": 0x478CD9, "Central de atendimento": 0x5489D3,
}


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
    """Render a branded header while leaving space for Discord fields."""
    label = re.sub(r"[`\r\n]", " ", section).upper()
    tag = f"[{label}]"
    if protocol:
        tag += " • " + re.sub(r"[`\r\n]", " ", str(protocol))
    header = f"```ini\n{tag[:180]}\n{COMMUNITY}\n```"
    limit = 4096 - len(header) - 2
    text = header if not description else f"{header}\n\n{description[:limit]}"
    card = discord.Embed(
        title=(title or section)[:256], description=text,
        colour=colour if colour is not None else COLORS.get(section, 0x5489D3),
        timestamp=timestamp,
    )
    if thumbnail:
        card.set_thumbnail(url=thumbnail)
    return card.set_footer(text=f"{COMMUNITY} • {section}")


def display_time(value: int | float | None, *, milliseconds: bool = True) -> str:
    if not value:
        return "—"
    epoch = int(value // 1000 if milliseconds else value)
    return f"<t:{epoch}:f>"
