import io
import json
from contextlib import suppress

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID, RG_REVIEW_CHANNEL
from ..panel_ui import NO_MENTIONS, legacy_panel_fields, panel_layout, send_panel
from ..presentation import embed_card
from ..runtime_logging import LOG, LoggedView, log_discord_failure
from .economy import Form
from .rg import CharacterError, mention_character
from .ssu import parse_hours, VoteError
from .whitelist import REVIEW_CHANNEL, respond

LEVELS = {
    1517622790620975285: 5, 1530234859812032532: 5, 1529614704891138129: 4,
    1529986893121454211: 4, 1570077425440923699: 3, 1529987798470492160: 3, 1530234582639841330: 2,
}


def admin_level(interaction):
    if interaction.guild_id != GUILD_ID:
        return 0
    return max((LEVELS.get(role.id, 0) for role in getattr(interaction.user, "roles", ())), default=0)


def dashboard(state):
    card = embed_card(section="Administração", title="⚙️ Painel administrativo",
                      description="Acompanhe as filas da equipe e o estado do servidor.")
    status = {"on": "🟢 Online", "off": "🔴 Offline"}.get(state.get("ssu", {}).get("estado"), "⚪ Sem estado")
    ballot = "Aberta" if state.get("votacao", {}).get("atual") else "Fechada"
    card.add_field(name="📡 Operação do servidor", value=f"{status} · votação **{ballot}**", inline=False)
    card.add_field(name="📥 Fila de análise", value=(
        f"**{len(state.get('pendentes', {}))}** pedidos de whitelist · **{len(state.get('rg_pendentes', {}))}** solicitações de RG"
    ), inline=False)
    card.add_field(name="📚 Registros da cidade", value=(
        f"**{len(state.get('rgs', {}))}** RGs · **{len(state.get('policial', {}).get('registros', {}))}** registros policiais\n"
        f"**{len(state.get('disciplina', {}).get('registros', {}))}** registros disciplinares · **{len(state.get('falhas', []))}** falhas registradas"
    ), inline=False)
    return card


class AdminView(LoggedView):
    def __init__(self, cog, persistent=True):
        super().__init__(timeout=None if persistent else 300)
        self.cog = cog

    @staticmethod
    def in_private_admin_channel(interaction):
        return (
            admin_level(interaction) >= 2 and interaction.channel is not None
            and not interaction.channel.permissions_for(interaction.guild.default_role).view_channel
        )

    async def interaction_check(self, interaction):
        if not self.in_private_admin_channel(interaction):
            await respond(interaction, "Painel exclusivo da administração em canal privado.")
            return False
        record = (await self.cog.store.read()).get("admin_paineis", {}).get(str(GUILD_ID), {})
        if not interaction.message or str(interaction.message.id) != str(record.get("msg_id")):
            await respond(interaction, "Use o painel administrativo mais recente.")
            return False
        return True

    @discord.ui.button(label="Atualizar", emoji="🔄", custom_id="gbrp:admin:refresh")
    async def refresh(self, interaction, _):
        await send_panel(interaction, dashboard(await self.cog.store.read()), self, edit=True)

    @discord.ui.button(label="Pendências", emoji="📥", custom_id="gbrp:admin:pending")
    async def pending(self, interaction, _):
        state = await self.cog.store.read()
        card = embed_card(section="Administração", title="Solicitações pendentes")
        for label, channel, records in (
            ("Whitelist", REVIEW_CHANNEL, state.get("pendentes", {})),
            ("RG", RG_REVIEW_CHANNEL, {key: row.get("msg_id") for key, row in state.get("rg_pendentes", {}).items()}),
        ):
            lines = [
                f"{mention_character(key)} • [Abrir](https://discord.com/channels/{GUILD_ID}/{channel}/{msg})"
                for key, msg in list(records.items())[:9] if msg
            ]
            card.add_field(name=label, value="\n".join(lines)[:1000] or "Nenhuma.", inline=False)
        await send_panel(interaction, card)

    @discord.ui.button(label="Backup de dados", emoji="💾", custom_id="gbrp:admin:backup")
    async def backup(self, interaction, _):
        if admin_level(interaction) < 5:
            return await respond(interaction, "O backup integral exige nível administrativo 5.")
        await interaction.response.defer(ephemeral=True)
        state = await self.cog.store.update(lambda current: current, backup="painel_admin")
        data = json.dumps(state, ensure_ascii=False, indent=2).encode()
        await send_panel(
            interaction, embed_card(section="Administração", title="Backup de estado", description="Guarde esta cópia em local privado."),
            files=[discord.File(io.BytesIO(data), "backup_gramado.json")],
        )

    @discord.ui.button(label="SSU", emoji="📡", custom_id="gbrp:admin:ssu")
    async def ssu(self, interaction, _):
        await self.server_menu(interaction)

    @discord.ui.button(label="Cargos", emoji="🏷️", custom_id="gbrp:admin:roles")
    async def roles(self, interaction, _):
        if admin_level(interaction) < 4:
            return await respond(interaction, "A gestão de cargos exige nível administrativo 4.")
        async def change(i, fields):
            if admin_level(i) < 4 or not fields["membro"].isdigit() or not fields["cargo"].isdigit():
                raise CharacterError("Informe IDs válidos ou confira sua permissão.")
            if fields["acao"].casefold() not in {"adicionar", "remover"}:
                raise CharacterError("Informe adicionar ou remover.")
            guild = i.guild
            role = guild.get_role(int(fields["cargo"]))
            target = await guild.fetch_member(int(fields["membro"]))
            if (
                not role or role.managed or role.id in LEVELS or role.is_default()
                or role.permissions.administrator or role.permissions.manage_roles or role.permissions.manage_guild
                or role >= guild.me.top_role or target.top_role >= guild.me.top_role
                or role >= i.user.top_role or target.top_role >= i.user.top_role
            ):
                raise CharacterError("Cargo protegido ou hierarquia insuficiente.")
            if fields["acao"].casefold() == "adicionar":
                await target.add_roles(role, reason=f"GBRP • {i.user.id}")
            else:
                await target.remove_roles(role, reason=f"GBRP • {i.user.id}")
            LOG.info("[ADMIN] Cargo %s | executor=%s | membro=%s | cargo=%s",
                     fields["acao"], i.user.id, target.id, role.id)
            await respond(i, "Cargo atualizado.")
        await interaction.response.send_modal(Form("Gerenciar cargo comum", (
            ("membro", "ID do membro", 22, 15), ("cargo", "ID do cargo", 22, 15),
            ("acao", "Adicionar ou remover", 15, 7),
        ), change))

    async def server_menu(self, interaction):
        if admin_level(interaction) < 3:
            return await respond(interaction, "Operação de SSU exige nível administrativo 3.")
        view = LoggedView(timeout=300)
        owner = interaction.user.id
        for name, action in (("Ligar SSU", "on"), ("Fechar SSU", "off"),
                             ("Abrir votação padrão", "vote"), ("Cancelar votação", "cancel")):
            button = discord.ui.Button(label=name)
            async def select(i, operation=action):
                if i.user.id != owner or admin_level(i) < 3:
                    return await respond(i, "Sem autorização.")
                cog = self.cog.bot.get_cog("SSU")
                if not cog:
                    return await respond(i, "Cog SSU indisponível.")
                await i.response.defer(ephemeral=True)
                try:
                    if operation in {"on", "off"}:
                        changed = await cog.switch(operation == "on")
                    elif operation == "vote":
                        await cog.open_vote(parse_hours(None))
                        changed = True
                    else:
                        changed = await cog.close_vote(cancel=True)
                except VoteError as error:
                    return await respond(i, str(error))
                await send_panel(i, embed_card(section="Administração", title="📡 SSU e votação",
                                               description="Estado atualizado." if changed else "O estado já estava conforme solicitado."),
                                 view)
            button.callback = select
            view.add_item(button)
        await send_panel(
            interaction, embed_card(section="Administração", title="📡 SSU e votação",
                                    description="Controle o status da cidade e a votação padrão."), view,
        )


class Panels(commands.Cog):
    painel = app_commands.Group(name="painel", description="Painéis do Gramado Brasil Roleplay",
                                guild_ids=[GUILD_ID], default_permissions=discord.Permissions.none())
    banco = app_commands.Group(name="banco", description="Administração Banrisul RP", parent=painel)

    def __init__(self, bot, store):
        self.bot, self.store = bot, store
        self.admin_view = AdminView(self)

    async def cog_load(self):
        self.bot.add_view(self.admin_view)

    def cog_unload(self):
        self.admin_view.stop()

    async def dispatch(self, interaction, name, callback, *args):
        cog = self.bot.get_cog(name)
        if not cog:
            LOG.error("Painel indisponível: cog %s não carregado.", name)
            return await respond(interaction, "Este módulo está indisponível. Consulte o log.")
        await getattr(cog, callback)(interaction, *args)

    @painel.command(name="whitelist", description="Envia painel de whitelist (staff)")
    @app_commands.describe(banner="Imagem opcional")
    async def whitelist(self, interaction: discord.Interaction, banner: discord.Attachment | None = None):
        await self.dispatch(interaction, "Whitelist", "panel", banner)

    @painel.command(name="adm", description="Cria ou atualiza painel administrativo fixo")
    async def admin(self, interaction: discord.Interaction):
        if not self.admin_view.in_private_admin_channel(interaction):
            return await respond(interaction, "Use o comando em um canal privado da administração.")
        await interaction.response.defer(ephemeral=True)
        state = await self.store.read()
        old = state.get("admin_paineis", {}).get(str(GUILD_ID), {})
        previous = None
        if str(old.get("canal_id")) == str(interaction.channel_id) and old.get("msg_id"):
            with suppress(discord.NotFound):
                previous = await interaction.channel.fetch_message(int(old["msg_id"]))
        view = panel_layout(dashboard(state), self.admin_view)
        if previous:
            await previous.edit(view=view, allowed_mentions=NO_MENTIONS, **legacy_panel_fields(previous))
            message = previous
        else:
            message = await interaction.channel.send(view=view, allowed_mentions=NO_MENTIONS)
        await self.store.update(lambda data: data.setdefault("admin_paineis", {}).update({
            str(GUILD_ID): {"canal_id": str(interaction.channel_id), "msg_id": str(message.id)}
        }))
        if not message.pinned:
            with log_discord_failure(LOG, "Painel publicado, mas não foi possível fixá-lo."):
                await message.pin(reason="Painel administrativo GBRP")
        await respond(interaction, f"Painel administrativo disponível em {message.jump_url}.")

    @painel.command(name="documentos", description="Gerencia funcionais automáticas e portes RP")
    async def documents(self, interaction: discord.Interaction):
        await self.dispatch(interaction, "Documents", "dashboard")

    @painel.command(name="policiais", description="Abre a central de operações policiais")
    async def police(self, interaction: discord.Interaction):
        await self.dispatch(interaction, "Police", "dashboard")

    @painel.command(name="punicao", description="Central disciplinar da staff")
    async def discipline(self, interaction: discord.Interaction):
        await self.dispatch(interaction, "Discipline", "dashboard")

    @painel.command(name="ticket", description="Central de suporte e administração de tickets")
    async def tickets(self, interaction: discord.Interaction):
        await self.dispatch(interaction, "Tickets", "dashboard")

    @banco.command(name="staff", description="Painel bancário administrativo")
    async def bank_staff(self, interaction: discord.Interaction):
        await self.dispatch(interaction, "Economy", "staff_panel")
