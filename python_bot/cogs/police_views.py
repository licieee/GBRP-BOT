"""Private police sessions and display helpers shared by the police workflows."""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from time import monotonic
from zoneinfo import ZoneInfo

import discord

from .bank_ui import BankCard, text_value
from .documents import INSTITUTIONS, NAMES, document_status, format_date, legacy_code
from .rg import CharacterError

ZONE = ZoneInfo("America/Sao_Paulo")
MAX_IDLE = 420


@dataclass
class PoliceSession:
    viewer: int
    allows: Callable[[discord.Interaction], bool]
    touched: float = field(default_factory=monotonic)

    def check(self, interaction):
        if interaction.user.id != self.viewer or not self.allows(interaction):
            raise CharacterError("Acesso restrito ao policial que abriu este painel.")
        now = monotonic()
        if now - self.touched >= MAX_IDLE:
            raise CharacterError("Este painel expirou. Abra novamente `/painel policiais`.")
        self.touched = now
        return True

    def card(self, interaction, title, body="", *, image=None):
        self.check(interaction)
        card = BankCard(self.viewer, "Registro policial", title, body, colour=0x0759A1,
                        guard=self.check, image=image)
        # Keep controls routable briefly after session expiry to explain how to reopen the panel.
        card.timeout = 600
        return card


def record_date(record):
    stamp = record.get("criado_em")
    if not stamp:
        return "Sem data"
    try:
        return datetime.fromtimestamp(stamp, ZONE).strftime("%d/%m/%Y")
    except (TypeError, ValueError, OverflowError, OSError):
        return "Data indisponível"


def character_documents(state, key, number):
    by_kind = {}
    for row in sorted(state.get("documentos", {}).values(), key=lambda d: d.get("em") or 0):
        if str(row.get("uid")) != key or str(row.get("rg")) != str(number) or row.get("tipo") not in {"funcional", "porte"}:
            continue
        if row["tipo"] == "porte":
            identity = "porte", ""
        else:
            identity = "funcional", row.get("v41Instituicao") or legacy_code(row) or row.get("instituicao") or ""
        by_kind[identity] = row
    return list(by_kind.values())


def document_line(row, *, detailed=False):
    is_functional = row["tipo"] == "funcional"
    if is_functional:
        code = row.get("v41Instituicao") or legacy_code(row)
        label = row.get("instituicao") or INSTITUTIONS.get(code, (None, "Identidade funcional"))[1]
    else:
        label = "Porte de arma RP"
    status = document_status(row)
    result = f"**{text_value(label, 95)}** • {NAMES.get(status, 'Indisponível')}"
    if row.get("validade"):
        result += f" • Validade {format_date(row['validade'])}"
    if detailed and is_functional and row.get("cargo"):
        result += f"\n-# Cargo {text_value(row['cargo'], 90)}"
    if detailed and status == "suspenso" and row.get("suspensoAte"):
        result += f"\n-# Suspensão até {format_date(row['suspensoAte'])}"
    return result


def private_error(interaction, text):
    # Error and permission replies must never edit the source V2 panel as plain content.
    if interaction.response.is_done():
        return interaction.followup.send(text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
    return interaction.response.send_message(text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none())
