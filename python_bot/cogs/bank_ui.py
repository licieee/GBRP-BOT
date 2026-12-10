"""Components V2 cards for the economic panels, using the GBRP presentation header."""

import discord

from ..config import GUILD_ID
from ..panel_ui import utf16_length, visual_money
from ..runtime_logging import interaction_failure
from .rg import CharacterError

PALETTE = {
    "Banrisul RP": 0x00569B, "Administração bancária": 0x244D86, "BVG": 0x0759A1,
    "Aplicações bancárias": 0x248046, "Criptomoedas": 0xD49B27,
    "Empresas RP": 0x245A83, "Facções RP": 0x753B4A, "Cassino RP": 0xD4AF37,
}
SECONDARY = discord.ButtonStyle.secondary
PRIMARY = discord.ButtonStyle.primary
SUCCESS = discord.ButtonStyle.success
DANGER = discord.ButtonStyle.danger
NO_MENTIONS = discord.AllowedMentions.none()


def text_value(value, maximum=80):
    return discord.utils.escape_markdown(" ".join(str(value).split()))[:maximum]


class BankCard(discord.ui.LayoutView):
    def __init__(self, owner, section, title, body="", *, protocol=None, colour=None, guard=None, image=None,
                 footer=None):
        super().__init__(timeout=420)
        self.owner = owner
        self.guard = guard
        self.container = discord.ui.Container(accent_colour=colour or PALETTE.get(section, 0x00569B))
        self.add_item(self.container)
        self.character_count = 0
        self.add_text(f"# {title}")
        if protocol:
            self.add_text(f"-# Protocolo • `{protocol}`")
        if body:
            sections = body.split("\n\n## ", 5)
            self.add_text(sections[0])
            for section in sections[1:]:
                self.container.add_item(discord.ui.Separator())
                self.add_text(f"## {section}")
        if image:
            self.container.add_item(discord.ui.MediaGallery(discord.MediaGalleryItem(image)))
        label = footer or ("Gramado Brasil Roleplay • Banrisul RP" if section in PALETTE
                           else f"Gramado Brasil Roleplay • {section}")
        self.footer = discord.ui.TextDisplay(f"-# {label}")
        self.footer_divider = discord.ui.Separator()
        self.container.add_item(self.footer_divider)
        self.container.add_item(self.footer)
        self.row = None
        self.has_controls = False

    def add_text(self, content):
        content = visual_money(content)
        self.character_count += utf16_length(content)
        if self.character_count > 3800:
            raise ValueError("O cartão financeiro excede o limite de texto. Use paginação ou anexo.")
        self.container.add_item(discord.ui.TextDisplay(content))

    def add_controls(self, control, *, separate=False):
        if separate or self.row is None or len(self.row.children) == 5:
            self.row = discord.ui.ActionRow()
            self.container.remove_item(self.footer_divider)
            self.container.remove_item(self.footer)
            if not self.has_controls:
                self.container.add_item(discord.ui.Separator())
                self.has_controls = True
            self.container.add_item(self.row)
            self.container.add_item(self.footer_divider)
            self.container.add_item(self.footer)
        self.row.add_item(control)
        if separate:
            self.row = None
        if self.total_children_count > 40:
            raise ValueError("O cartão financeiro excede o limite de componentes.")

    def new_row(self):
        self.row = None

    def button(self, label, action, *, emoji=None, style=SECONDARY, disabled=False):
        button = discord.ui.Button(label=label, emoji=emoji, style=style, disabled=disabled)
        button.callback = action
        self.add_controls(button)
        return button

    def select(self, choices, action, *, placeholder="Selecione uma opção"):
        menu = discord.ui.Select(placeholder=placeholder, options=[
            discord.SelectOption(label=str(label)[:100], value=str(value), description=str(detail)[:100] if detail else None)
            for value, label, detail in choices
        ])

        async def select(interaction):
            await action(interaction, menu.values[0])

        menu.callback = select
        self.add_controls(menu, separate=True)

    def user_select(self, action, *, placeholder="Selecione um membro do Discord"):
        menu = discord.ui.UserSelect(placeholder=placeholder)

        async def select(interaction):
            member = menu.values[0]
            if member.bot:
                raise CharacterError("Selecione um membro do servidor.")
            await action(interaction, member.id)

        menu.callback = select
        self.add_controls(menu, separate=True)

    async def interaction_check(self, interaction):
        if interaction.guild_id != GUILD_ID or interaction.user.id != self.owner:
            await notice(interaction, "Painel indisponível", "Abra seu próprio painel.")
            return False
        if self.guard and not self.guard(interaction):
            await notice(interaction, "Acesso restrito", "Sua autorização para este painel expirou.")
            return False
        return True

    async def on_error(self, interaction, error, item):
        if isinstance(error, CharacterError):
            await notice(interaction, "Operação indisponível", str(error))
        else:
            await interaction_failure(interaction, error, f"Economia.{type(item).__name__}")


async def present(interaction, card, *, file=None, edit=False):
    if file:
        card.container.remove_item(card.footer_divider)
        card.container.remove_item(card.footer)
        card.container.add_item(discord.ui.File(f"attachment://{file.filename}"))
        card.container.add_item(card.footer_divider)
        card.container.add_item(card.footer)
    options = dict(view=card, allowed_mentions=NO_MENTIONS)
    if interaction.response.is_done():
        if file:
            options["attachments"] = [file]
        await interaction.edit_original_response(**options)
    elif edit and interaction.message and interaction.message.flags.components_v2:
        await interaction.response.edit_message(attachments=[file] if file else [], **options)
    else:
        if file:
            options["file"] = file
        await interaction.response.send_message(ephemeral=True, **options)


async def notice(interaction, title, body):
    card = BankCard(interaction.user.id, "Banrisul RP", title, body)
    if interaction.response.type in {discord.InteractionResponseType.deferred_message_update,
                                     discord.InteractionResponseType.message_update}:
        await interaction.followup.send(view=card, ephemeral=True, allowed_mentions=NO_MENTIONS)
    else:
        await present(interaction, card)


def paginate(items, page, size=10):
    last = max(0, (len(items) - 1) // size)
    page = min(max(0, page), last)
    return items[page * size:(page + 1) * size], page, last


def navigation(card, refresh, back=None, page=0, last=0):
    if page:
        card.button("Anterior", lambda i: refresh(i, page - 1), emoji="⬅️")
    if page < last:
        card.button("Próxima", lambda i: refresh(i, page + 1), emoji="➡️")
    card.button("Atualizar", lambda i: refresh(i, page), emoji="🔄")
    if back:
        card.button("Voltar", back, emoji="↩️")
