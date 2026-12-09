import re
import unicodedata
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID
from ..storage import MySQLStorage
from .rg import GUILD, SLOTS
from .rg_photo import eligible, owner_and_slot, slot_key, timestamp

HIGH_COMMAND = 1531391318914240664
INSTITUTIONS = {
    "PC": (1529990606506692678, 'Polícia Civil (PCRS)', None),
    "BM": (1529988637956112574, 'Brigada Militar (BMRS)', None),
    "PRF": (1529990696256405656, 'Polícia Rodoviária Federal', None),
    "PF": (1529990770491392091, 'Polícia Federal', None),
    "SAMU": (1531419369781985290, 'SAMU', None),
    "CBMRS": (1531418087805550723, 'Corpo de Bombeiros Militar (CBMRS)', None),
    "DC": (1531489479615840337, 'Defesa Civil', None),
    "MP": (1529990806918795394, 'Ministério Público Estadual', None),
    "MPF": (1532089609121566791, 'Ministério Público Federal', None),
    "GOV": (1531423803408912405, 'Governo Estadual — Governador', 'Governador'),
    "VGOV": (1531424864072761364, 'Governo Estadual — Vice-governador', 'Vice-governador'),
    "MGOV": (1531426372583559208, 'Governo Estadual — Membro do Governo', 'Membro do Governo'),
    "PREF": (1531424418436354048, 'Prefeitura Municipal — Prefeito', 'Prefeito'),
    "VPREF": (1531425933729337364, 'Prefeitura Municipal — Vice-prefeito', 'Vice-prefeito'),
    "MPREF": (1531426831817900162, 'Prefeitura Municipal — Membro da Prefeitura', 'Membro da Prefeitura'),
    "DEPEST": (1531417189729435758, 'Assembleia Legislativa — Deputado Estadual', 'Deputado Estadual'),
    "PTJ": (1531420294474891264, 'Tribunal de Justiça — Presidente do Tribunal de Justiça', 'Presidente do Tribunal de Justiça'),
    "VTJ": (1531420673233260686, 'Tribunal de Justiça — Vice-presidente do Tribunal de Justiça', 'Vice-presidente do Tribunal de Justiça'),
    "DESEMB": (1531421767950930041, 'Tribunal de Justiça — Desembargador', 'Desembargador'),
    "JUIZ": (1531421996473385091, 'Tribunal de Justiça — Juiz', 'Juiz'),
    "POAB": (1531422462976463078, 'OAB — Presidente da OAB', 'Presidente da OAB'),
    "VOAB": (1531422798147223562, 'OAB — Vice-presidente da OAB', 'Vice-presidente da OAB'),
    "ADV": (1531421181964451951, 'OAB — Advogado', 'Advogado'),
    "DP": (1531876225122045962, 'Defensoria Pública — Defensor público', 'Defensor público'),
}
NAMES = {"ativo": "Ativa", "suspenso": "Suspensa", "revogado": "Revogada", "vencido": "Vencida", "arquivado": "Arquivada"}
ZONE = ZoneInfo("America/Sao_Paulo")


def normalized(value):
    text = unicodedata.normalize("NFD", str(value or "")).lower()
    return re.sub(r"[^a-z0-9]", "", text)


def legacy_code(document):
    actual = normalized(document.get("instituicao"))
    fallback = {"policiacivil": "PC", "pcrs": "PC", "brigadamilitar": "BM", "bmrs": "BM", "corpodebombeiros": "CBMRS"}
    return next(
        (code for code, (_, name, _) in INSTITUTIONS.items() if actual in {normalized(code), normalized(name)}),
        fallback.get(actual),
    )


def valid_profiles(data, owner):
    keys = [slot_key(owner, slot) for slot in (1, 2)]
    return {key: data["rgs"][key] for key in keys if eligible(data["rgs"].get(key))}


def add_event(doc, action, note):
    doc.setdefault("historico", []).append({
        "acao": action, "autor": None, "em": timestamp(), "motivo": note, "validade": doc.get("validade"),
    })


def sync_member(data, owner, roles):
    codes = [code for code, (role, _, _) in INSTITUTIONS.items() if role in roles]
    high = HIGH_COMMAND in roles
    institution = data.setdefault("v41Institucional", {})
    documents = data.setdefault("documentos", {})
    profiles = valid_profiles(data, owner)
    owner_slots = {slot_key(owner, 1), slot_key(owner, 2)}
    matches = [doc for doc in documents.values()
               if str(doc.get("uid")) in owner_slots and doc.get("tipo") == "funcional" and not doc.get("arquivadoEm")]
    if str(owner) not in institution and not codes and not high and not matches:
        return
    person = institution.setdefault(str(owner), {})
    person.update(codigos=codes, alto=high)
    bindings = person.setdefault("escolhas", {})
    for doc in matches:
        if not doc.get("v41Instituicao") and (code := legacy_code(doc)):
            doc.update(v41Instituicao=code, v41Vinculo=False)
    for code, (_, institution_name, rank) in INSTITUTIONS.items():
        member = code in codes
        binding = bindings.get(code)
        if binding and (
            binding["uid"] not in profiles or profiles[binding["uid"]]["numero"] != binding["rg"]
        ):
            bindings.pop(code, None)
            binding = None
        old = sorted(
            (doc for doc in matches if doc.get("v41Instituicao") == code and
             str(doc["uid"]) in profiles and profiles[str(doc["uid"])]["numero"] == doc["rg"]),
            key=lambda doc: doc.get("em") or 0, reverse=True,
        )
        if member and not binding:
            prior_keys = {str(doc["uid"]) for doc in old}
            key = next(iter(profiles)) if len(profiles) == 1 else next(iter(prior_keys)) if len(prior_keys) == 1 else None
            if key:
                binding = bindings[code] = {"uid": key, "rg": profiles[key]["numero"]}
        selected = next((doc for doc in old if binding and str(doc["uid"]) == binding["uid"]), None)
        title = rank or ("Alto Comando" if high else "Integrante")
        if member and binding and selected is None:
            identifier = "FUNC-" + uuid4().hex[:10].upper()
            selected = {
                "id": identifier, "tipo": "funcional", "uid": binding["uid"], "rg": binding["rg"],
                "nome": profiles[binding["uid"]]["nome"], "em": timestamp(), "validade": None, "status": "ativo",
                "emissor": None, "instituicao": institution_name, "cargo": title, "matricula": identifier,
                "v41Instituicao": code, "v41Vinculo": True, "historico": [],
            }
            add_event(selected, "emissão automática", "Cargo institucional confirmado.")
            documents[identifier] = selected
        for doc in old:
            active = member and doc is selected
            if doc.get("v41Vinculo") != active:
                doc["v41Vinculo"] = active
                add_event(doc, "vínculo restabelecido" if active else "vínculo encerrado",
                          "Cargo institucional confirmado." if active else "Cargo removido ou vínculo transferido.")
            if active:
                doc["nome"] = profiles[str(doc["uid"])]["nome"]
                if doc.get("cargo") != title:
                    doc["cargo"] = title
                    add_event(doc, "classificação atualizada", title)


def document_status(row):
    now = timestamp()
    if row.get("arquivadoEm"):
        return "arquivado"
    if row.get("status") == "revogado" or (row.get("v41Instituicao") and not row.get("v41Vinculo")):
        return "revogado"
    if row.get("validade") and row["validade"] <= now:
        return "vencido"
    if row.get("status") == "suspenso" and row.get("suspensoAte") and row["suspensoAte"] <= now:
        return "ativo"
    return row.get("status")


def format_date(value):
    return datetime.fromtimestamp(value / 1000, ZONE).strftime("%d/%m/%Y") if value else "—"


class BindingView(discord.ui.View):
    def __init__(self, cog, owner, codes, profiles):
        super().__init__(timeout=300)
        self.cog, self.owner = cog, owner
        self.selection = discord.ui.Select(placeholder="Escolha a instituição e o personagem", options=[
            discord.SelectOption(label=f"{INSTITUTIONS[code][1]} • Personagem {owner_and_slot(key)[1]}"[:100],
                                 value=f"{code}:{key}")
            for code in codes for key in profiles
        ][:25])
        self.selection.callback = self.bind
        self.add_item(self.selection)

    async def bind(self, interaction):
        if interaction.user.id != self.owner or interaction.guild_id != GUILD_ID:
            return await interaction.response.send_message("Painel de outro jogador.", ephemeral=True)
        code, key = self.selection.values[0].split(":", 1)
        roles = await self.cog.roles_for(interaction.guild, self.owner)
        def set_binding(data):
            sync_member(data, self.owner, roles)
            person = data["v41Institucional"].get(str(self.owner), {})
            profiles = valid_profiles(data, self.owner)
            if code not in person.get("codigos", []) or code in person["escolhas"] or key not in profiles:
                return False
            person["escolhas"][code] = {"uid": key, "rg": profiles[key]["numero"]}
            sync_member(data, self.owner, roles)
            return True
        if await self.cog.store.update(set_binding):
            await interaction.response.edit_message(content="Identidade funcional vinculada.", embeds=[], view=None)
        else:
            await interaction.response.send_message("Vínculo indisponível. Execute /funcional novamente.", ephemeral=True)


class Documents(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store

    @staticmethod
    async def roles_for(guild, owner):
        try:
            member = await guild.fetch_member(owner)
        except discord.NotFound:
            return set()
        return {role.id for role in member.roles}

    @commands.Cog.listener()
    async def on_member_update(self, before, after):
        if before.guild.id == GUILD_ID and before.roles != after.roles:
            await self.store.update(lambda data: sync_member(data, after.id, {role.id for role in after.roles}))

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        if member.guild.id == GUILD_ID:
            await self.store.update(lambda data: sync_member(data, member.id, set()))

    @app_commands.guilds(GUILD)
    @app_commands.command(name="funcional", description="Consulte identidades funcionais RP")
    @app_commands.describe(pessoa="Membro a consultar (opcional)", personagem="Qual RG do jogador?")
    @app_commands.choices(personagem=SLOTS)
    async def functional(self, interaction: discord.Interaction, pessoa: discord.User | None = None,
                         personagem: int | None = None):
        if interaction.guild_id != GUILD_ID:
            return await interaction.response.send_message("Comando exclusivo do Gramado Brasil Roleplay.", ephemeral=True)
        await interaction.response.defer(ephemeral=True)
        owner = (pessoa or interaction.user).id
        roles = await self.roles_for(interaction.guild, owner)
        await self.store.update(lambda data: sync_member(data, owner, roles))
        data = await self.store.read()
        profiles = valid_profiles(data, owner)
        person = data.get("v41Institucional", {}).get(str(owner), {})
        pending = [code for code in person.get("codigos", []) if code not in person.get("escolhas", {})]
        card = discord.Embed(title="🪪 Identidade funcional", description=f"Titular: <@{owner}>")
        if not profiles or personagem is not None and slot_key(owner, personagem) not in profiles:
            card.add_field(name="RG", value="Nenhum RG aprovado para esta consulta.", inline=False)
        for key, rg in profiles.items():
            _, slot = owner_and_slot(key)
            if personagem is not None and slot != personagem:
                continue
            card.add_field(name=f"Personagem {slot}", value=f"{rg.get('nome', '—')} • RG {rg['numero']}", inline=False)
            selected = {}
            for item in sorted(data.get("documentos", {}).values(), key=lambda doc: doc.get("em") or 0):
                if (
                    str(item.get("uid")) == key and item.get("rg") == rg["numero"]
                    and item.get("tipo") == "funcional" and item.get("v41Instituicao") and not item.get("arquivadoEm")
                ):
                    selected[item["v41Instituicao"]] = item
            for item in selected.values():
                if len(card.fields) >= 23 or len(card) > 5000:
                    break
                card.add_field(name=str(item.get("instituicao") or "Instituição")[:256], value=(
                    f"Classificação: {item.get('cargo') or 'Integrante'}\n"
                    f"Matrícula: {item.get('matricula') or item['id']}\n"
                    f"Emissão: {format_date(item.get('em'))}\n"
                    f"Validade: {format_date(item['validade']) if item.get('validade') else 'Vínculo institucional'}\n"
                    f"Situação: {NAMES.get(document_status(item), 'Indisponível')}"
                )[:800], inline=False)
            if not selected:
                card.add_field(name="Identidade funcional", value="Nenhuma emitida para este personagem.", inline=False)
        if pending:
            card.add_field(name="Vínculo pendente", value=" • ".join(INSTITUTIONS[code][1] for code in pending)[:950],
                           inline=False)
        view = BindingView(self, owner, pending, profiles) if pending and profiles and owner == interaction.user.id else None
        await interaction.edit_original_response(embed=card, view=view)
