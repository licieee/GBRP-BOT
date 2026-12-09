import io

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID, STAFF_ROLES
from ..storage import MySQLStorage

DISCIPLINE_ROLES = (
    STAFF_ROLES - {1531410607939649568, 1531410769223221289}
) | {1530234372370993355, 1518606544348909710, 1529658692004479127, 1529614749082456104, 1570076982635667476}
TYPES = {
    "verbal": "Advertência verbal", "escrita": "Advertência escrita",
    "suspensao": "Suspensão", "banimento": "Banimento permanente", "expulsao": "Expulsão temporária (legado)",
}


def disciplinary_access(interaction):
    return interaction.guild_id == GUILD_ID and any(
        role.id in DISCIPLINE_ROLES for role in getattr(interaction.user, "roles", ())
    )


def visible_history(data, owner):
    records = [
        record for record in data.get("disciplina", {}).get("registros", {}).values()
        if str(record.get("alvo")) == str(owner)
    ]
    records.sort(key=lambda record: record.get("criadoEm") or 0, reverse=True)
    old = data.get("punicoes", {}).get(str(owner), [])
    return records, old if isinstance(old, list) else []


def status(record):
    for field, label in (("revogada", "Revogada"), ("arquivada", "Arquivada"), ("encerradaEm", "Cumprida")):
        if record.get(field):
            return label
    return {"erro": "Falha na aplicação", "preparando": "Em processamento"}.get(record.get("estado"), "Ativa")


def written_quantity(record):
    value = record.get("quantidade")
    return value if type(value) is int and 1 <= value <= 4 else 1


class HistoryView(discord.ui.View):
    def __init__(self, cog, viewer, person, rows, page=0):
        super().__init__(timeout=300)
        self.cog, self.viewer, self.person, self.page = cog, viewer, person, page
        if rows:
            options = [
                discord.SelectOption(
                    label=f"{record['id']} • {TYPES.get(record.get('tipo'), 'Punição')}"[:100],
                    description=str(record.get("motivo") or "—")[:100], value=str(record["id"]),
                )
                for record in rows
            ]
            select = discord.ui.Select(placeholder="Consultar registro", options=options)
            select.callback = self.detail
            self.select = select
            self.add_item(select)

    async def interaction_check(self, interaction):
        if interaction.user.id == self.viewer and disciplinary_access(interaction):
            return True
        await interaction.response.send_message("Histórico restrito à staff que abriu a consulta.", ephemeral=True)
        return False

    async def detail(self, interaction):
        rows, _ = visible_history(await self.cog.store.read(), self.person)
        record = next((item for item in rows if str(item.get("id")) == self.select.values[0]), None)
        if not record:
            return await interaction.response.send_message("Registro indisponível.", ephemeral=True)
        embed = discord.Embed(title=f"Punição {record['id']}", description=str(record.get("motivo") or "—")[:2000])
        embed.add_field(name="Situação", value=status(record))
        files = []
        for evidence in record.get("evidencias", [])[:8]:
            if evidence.startswith("arquivo:"):
                name = evidence[8:]
                if data := await self.cog.store.read_attachment("prova:" + name):
                    files.append(discord.File(io.BytesIO(data), filename=name))
            elif evidence.startswith(("https://", "http://")):
                embed.add_field(name="Prova", value=evidence[:1000], inline=False)
        await interaction.response.send_message(embed=embed, files=files, ephemeral=True)

    @discord.ui.button(label="Anterior", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page - 1, update=True)

    @discord.ui.button(label="Próxima", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, _):
        await self.cog.render(interaction, self.person, self.page + 1, update=True)


class Discipline(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store

    async def render(self, interaction, owner, page, update=False):
        rows, old = visible_history(await self.store.read(), owner)
        pages = max(1, (len(rows) + 19) // 20)
        page = max(0, min(page, pages - 1))
        current = rows[page * 20:(page + 1) * 20]
        active = sum(
            written_quantity(row) for row in rows if row.get("tipo") == "escrita"
            and row.get("estado") == "ativa" and not row.get("arquivada") and not row.get("revogada")
        )
        lines = [f"**{record['id']}** — {TYPES.get(record.get('tipo'), 'Punição')} • {status(record)}" for record in current]
        embed = discord.Embed(title="Histórico Disciplinar", description=(
            f"**Jogador:** <@{owner}>\n**Advertências escritas ativas:** {active}/4\n"
            f"**Registros novos:** {len(rows)}\n**Advertências antigas:** {len(old)}\n\n"
            + ("\n".join(lines) if lines else "Nenhum registro.")
        ))
        embed.set_footer(text=f"Página {page + 1}/{pages}")
        view = HistoryView(self, interaction.user.id, owner, current, page)
        view.previous.disabled = page == 0
        view.next.disabled = page == pages - 1
        if old:
            filename = "advertencias-legadas.txt"
            text = "\n\n".join(
                f"Registro #{index}\n{entry.get('motivo') or 'Advertência antiga'}"
                for index, entry in enumerate(old, 1) if isinstance(entry, dict)
            )
            files = [discord.File(io.BytesIO(text.encode()), filename=filename)]
        else:
            files = []
        if update:
            await interaction.response.edit_message(embed=embed, view=view)
        else:
            await interaction.edit_original_response(embed=embed, view=view, attachments=files)

    @app_commands.guilds(discord.Object(id=GUILD_ID))
    @app_commands.default_permissions()
    @app_commands.command(name="historico", description="Consultar histórico disciplinar (somente staff)")
    @app_commands.describe(pessoa="Selecione o jogador")
    async def history(self, interaction: discord.Interaction, pessoa: discord.User):
        if not disciplinary_access(interaction):
            return await interaction.response.send_message(
                "Você não possui um cargo autorizado para o Sistema Disciplinar.", ephemeral=True,
            )
        await interaction.response.defer(ephemeral=True)
        await self.render(interaction, pessoa.id, 0)
