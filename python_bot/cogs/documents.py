import re
import unicodedata
from datetime import datetime
from uuid import uuid4
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.ext import commands

from ..config import GUILD_ID, HIGH_COMMAND_ROLE
from ..panel_ui import send_panel
from ..presentation import ACCENTS, embed_card
from ..runtime_logging import LOG, LoggedView
from ..storage import MySQLStorage
from .bank_ui import paginate, text_value
from .document_dashboard import DENIED, DocumentsPanel, DocumentView, document_access
from .economy import Form
from .rg import CharacterError, GUILD, SLOTS
from .rg_photo import eligible, owner_and_slot, slot_key, timestamp
from .whitelist import respond

HIGH_COMMAND = HIGH_COMMAND_ROLE
PERMIT_MODELS = {"colt_m1911": "Colt M1911", "beretta_m9": "Beretta M9"}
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


def sync_member(data, owner, roles, *, institution_code=None):
    codes = [code for code, (role, _, _) in INSTITUTIONS.items() if role in roles]
    high = HIGH_COMMAND in roles
    institution = data.setdefault("v41Institucional", {})
    documents = data.setdefault("documentos", {})
    profiles = valid_profiles(data, owner)
    owner_slots = {slot_key(owner, 1), slot_key(owner, 2)}
    matches = [doc for doc in documents.values()
               if str(doc.get("uid")) in owner_slots and doc.get("tipo") == "funcional" and not doc.get("arquivadoEm")]
    if institution_code is not None:
        matches = [doc for doc in matches if (doc.get("v41Instituicao") or legacy_code(doc)) == institution_code]
    if str(owner) not in institution and not codes and not high and not matches:
        return
    person = institution.setdefault(str(owner), {})
    person.update(codigos=codes, alto=high)
    bindings = person.setdefault("escolhas", {})
    for doc in matches:
        if not doc.get("v41Instituicao") and (code := legacy_code(doc)):
            doc.update(v41Instituicao=code, v41Vinculo=False)
    for code, (_, institution_name, rank) in INSTITUTIONS.items():
        if institution_code is not None and code != institution_code:
            continue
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


def register_functional(data, owner, roles, code, uid, rg, author, note, *, issue):
    if code not in INSTITUTIONS or INSTITUTIONS[code][0] not in roles:
        raise CharacterError("O cargo institucional do titular não está ativo.")
    profiles = valid_profiles(data, owner)
    if uid not in profiles or profiles[uid]["numero"] != rg:
        raise CharacterError("O RG selecionado mudou ou deixou de estar aprovado.")
    person = data.setdefault("v41Institucional", {}).setdefault(str(owner), {})
    person.update(codigos=[key for key, (role, _, _) in INSTITUTIONS.items() if role in roles],
                  alto=HIGH_COMMAND in roles)
    choices = person.setdefault("escolhas", {})
    binding = choices.get(code)
    if binding and binding["uid"] in profiles and profiles[binding["uid"]]["numero"] == binding["rg"] and binding["uid"] != uid:
        raise CharacterError("Esta instituição já está vinculada a outro personagem aprovado.")
    docs = data.setdefault("documentos", {})
    if any(row.get("tipo") == "funcional" and not row.get("arquivadoEm") and row.get("v41Vinculo") is not False
           and row.get("status", "ativo") != "revogado"
           and (row.get("v41Instituicao") or legacy_code(row)) == code
           and (other := str(row.get("uid"))) != uid and other in profiles
           and profiles[other]["numero"] == row.get("rg") for row in docs.values()):
        raise CharacterError("Já existe uma funcional vinculada a outro personagem aprovado.")
    if not binding or binding["uid"] != uid or binding["rg"] != rg:
        choices[code] = {"uid": uid, "rg": rg, "autor": author, "em": timestamp(), "motivo": note}
    if not issue:
        return None
    existing = frozenset(docs)
    sync_member(data, owner, roles, institution_code=code)
    match = next(((key, doc) for key, doc in docs.items() if doc.get("tipo") == "funcional" and doc.get("v41Vinculo")
                  and doc.get("v41Instituicao") == code and str(doc.get("uid")) == uid and doc.get("rg") == rg), None)
    if not match or document_status(match[1]) not in {"ativo", "suspenso"}:
        raise CharacterError("A emissão está indisponível para este vínculo. Consulte o documento existente.")
    key, row = match
    created = key not in existing
    if created:
        row["emissor"] = author
        add_event(row, "emissão pelo Alto Comando", note)
        row["historico"][-1]["autor"] = author
    return row, created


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


def document_actions(row):
    actions = {
        "ativo": ("suspender", "revogar", "renovar"),
        "suspenso": ("reativar", "revogar"),
        "vencido": ("renovar", "revogar"),
    }.get(document_status(row), ())
    return tuple(action for action in actions if action != "renovar" or row["tipo"] == "porte")


def permit_models_text(row):
    models = row.get("armas")
    if not isinstance(models, (list, tuple)):
        return ""
    return ", ".join(name for code, name in PERMIT_MODELS.items() if code in models)


def document_panel(title, description):
    return embed_card(section="Registro institucional", title=title, colour=0x1F3A70, description=description).set_footer(
        text="Gramado Brasil Roleplay • Documentos exclusivamente RP",
    )


def format_date(value):
    return datetime.fromtimestamp(value / 1000, ZONE).strftime("%d/%m/%Y") if value else "—"


def functional_cards(owner, profiles, documents, personagem=None, thumbnail=None):
    status_style = {
        "ativo": ("🟢 ATIVA", ACCENTS["success"]), "suspenso": ("🟡 SUSPENSA", ACCENTS["warning"]),
        "revogado": ("🔴 REVOGADA", ACCENTS["danger"]), "vencido": ("🔴 VENCIDA", ACCENTS["danger"]),
    }
    cards = []
    for key, rg in profiles.items():
        _, slot = owner_and_slot(key)
        if personagem is not None and slot != personagem:
            continue
        selected = {}
        for item in sorted(documents.values(), key=lambda doc: doc.get("em") or 0):
            if (
                str(item.get("uid")) == key and item.get("rg") == rg["numero"]
                and item.get("tipo") == "funcional" and item.get("v41Instituicao") and not item.get("arquivadoEm")
            ):
                selected[item["v41Instituicao"]] = item
        identity = f"**{discord.utils.escape_markdown(str(rg.get('nome') or '—')[:100])}**\n"
        identity += f"Personagem **{slot}**  •  RG `{rg['numero']}`  •  <@{owner}>"
        if not selected:
            cards.append(embed_card(
                section="Registro institucional", title="🪪 Identidade funcional", thumbnail=thumbnail,
                description=identity + "\n\nNenhuma identidade funcional emitida para este personagem.",
            ))
        for item in selected.values():
            status, colour = status_style.get(document_status(item), ("⚪ INDISPONÍVEL", ACCENTS["neutral"]))
            card = embed_card(
                section="Registro institucional", title="🪪 " + str(item.get("instituicao") or "Identidade funcional")[:240],
                description=identity, protocol=item.get("matricula") or item["id"], colour=colour, thumbnail=thumbnail,
            )
            card.add_field(name="🛡️ Cargo ou classificação", value=str(item.get("cargo") or "Integrante")[:256], inline=False)
            card.add_field(name="📌 Situação", value=f"**{status}**", inline=True)
            card.add_field(name="📅 Emissão", value=format_date(item.get("em")), inline=True)
            card.add_field(name="⌛ Validade", value=format_date(item["validade"]) if item.get("validade") else "Vínculo institucional", inline=True)
            if document_status(item) == "suspenso" and item.get("suspensoAte"):
                card.add_field(name="Suspensão até", value=format_date(item["suspensoAte"]), inline=False)
            cards.append(card)
    if not cards:
        cards.append(embed_card(
            section="Registro institucional", title="🪪 Identidade funcional", thumbnail=thumbnail,
            description=f"**Titular:** <@{owner}>\n\nNenhum RG aprovado para esta consulta.",
        ))
    return cards


class FunctionalView(LoggedView):
    def __init__(self, cog, owner, viewer, cards, codes, profiles):
        super().__init__(timeout=300)
        self.cog, self.owner, self.viewer, self.cards = cog, owner, viewer, cards
        self.page = 0
        if len(cards) == 1:
            self.remove_item(self.previous)
            self.remove_item(self.next)
        if owner == viewer and codes and profiles:
            for key in profiles:
                _, slot = owner_and_slot(key)
                selection = discord.ui.Select(placeholder=f"Vincular instituição • Personagem {slot}", options=[
                    discord.SelectOption(label=INSTITUTIONS[code][1][:100], value=f"{code}:{key}") for code in codes
                ])
                async def bind_callback(interaction, select=selection):
                    await self.bind(interaction, select.values[0])
                selection.callback = bind_callback
                self.add_item(selection)

    def current(self):
        card = self.cards[self.page].copy()
        if len(self.cards) > 1:
            card.set_footer(text=f"Gramado Brasil Roleplay • Identidade funcional {self.page + 1}/{len(self.cards)}")
        self.previous.disabled = self.page == 0
        self.next.disabled = self.page == len(self.cards) - 1
        return card

    async def interaction_check(self, interaction):
        if interaction.user.id == self.viewer and interaction.guild_id == GUILD_ID:
            return True
        await interaction.response.send_message("Painel de outro jogador.", ephemeral=True)
        return False

    @discord.ui.button(label="Anterior", emoji="⬅️", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction, _):
        self.page = max(0, self.page - 1)
        await send_panel(interaction, self.current(), self, edit=True)

    @discord.ui.button(label="Próxima", emoji="➡️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction, _):
        self.page = min(len(self.cards) - 1, self.page + 1)
        await send_panel(interaction, self.current(), self, edit=True)

    async def bind(self, interaction, selection):
        if interaction.user.id != self.owner or interaction.guild_id != GUILD_ID:
            return await interaction.response.send_message("Painel de outro jogador.", ephemeral=True)
        code, key = selection.split(":", 1)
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
            await send_panel(interaction, embed_card(section="Registro institucional",
                             title="Identidade funcional vinculada",
                             description="Execute /funcional para ver o documento atualizado."), edit=True)
        else:
            await interaction.response.send_message("Vínculo indisponível. Execute /funcional novamente.", ephemeral=True)


class Documents(commands.Cog):
    def __init__(self, bot: commands.Bot, store: MySQLStorage):
        self.bot, self.store = bot, store
        self.panel = DocumentsPanel(self)

    async def cog_load(self):
        self.bot.add_view(self.panel)

    def cog_unload(self):
        self.panel.stop()

    @commands.Cog.listener()
    async def on_ready(self):
        try:
            await self.panel.publish(initial=True)
        except Exception:
            LOG.exception("[DOCUMENTOS] Falha ao publicar o painel no canal de funcionais.")

    @staticmethod
    async def roles_for(guild, owner):
        try:
            member = await guild.fetch_member(owner)
        except discord.NotFound:
            return set()
        return set() if member.bot else {role.id for role in member.roles}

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
        target = pessoa or interaction.user
        pending = [code for code in pending if code in INSTITUTIONS]
        cards = functional_cards(owner, profiles, data.get("documentos", {}), personagem,
                                 target.display_avatar.url)
        if pending:
            codes = " • ".join(INSTITUTIONS[code][1] for code in pending)
            for card in cards:
                card.add_field(name="🔗 Vínculo pendente", value=codes[:1000], inline=False)
        view = FunctionalView(self, owner, interaction.user.id, cards, pending, profiles)
        await send_panel(interaction, view.current(), view)

    async def dashboard(self, interaction):
        if not document_access(interaction):
            return await respond(interaction, DENIED)
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            message = await self.panel.publish()
        except CharacterError as error:
            return await respond(interaction, str(error))
        await respond(interaction, f"Central de Documentos disponível em {message.jump_url}.")

    async def lookup_documents(self, interaction, *, mode="list", edit=False):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para consultar documentos.")
        view = DocumentView(interaction.user.id)
        user = discord.ui.UserSelect(placeholder="Selecione o titular dos documentos")

        async def choose(i):
            owner = user.values[0].id
            if mode == "issue":
                await self.select_permit_profile(i, owner)
            elif mode in {"functional", "register"}:
                await self.select_institution(i, owner, mode)
            else:
                await self.document_registry(i, owner, mode=mode)

        user.callback = choose
        view.add_item(user)
        title = {"list": "🔎 Consultar cadastros", "issue": "📋 Emitir porte", "manage": "⚙️ Gerenciar documentos",
                 "functional": "🪪 Emitir funcional", "register": "🗂️ Cadastrar vínculo"}[mode]
        card = document_panel(title, "**Etapa 1 • Titular**\nSelecione o membro para continuar.")
        await send_panel(interaction, card, view, edit=edit)

    async def select_institution(self, interaction, owner, mode):
        if not document_access(interaction):
            return await respond(interaction, DENIED)
        roles = await self.roles_for(interaction.guild, owner)
        codes = [code for code, (role, _, _) in INSTITUTIONS.items() if role in roles]
        view = DocumentView(interaction.user.id)
        if codes:
            select = discord.ui.Select(placeholder="Selecione a instituição", options=[
                discord.SelectOption(label=INSTITUTIONS[code][1], value=code) for code in codes
            ])
            select.callback = lambda i: self.select_functional_profile(i, owner, select.values[0], mode)
            view.add_item(select)
        back = discord.ui.Button(label="Voltar", emoji="↩️")
        back.callback = lambda i: self.lookup_documents(i, mode=mode, edit=True)
        view.add_item(back)
        description = "Escolha a instituição vinculada aos cargos do membro." if codes else (
            "O membro precisa ter um cargo institucional válido no servidor."
        )
        card = document_panel("🏛️ Selecionar instituição", f"**Etapa 2 • Instituição**\n**Titular:** <@{owner}>\n{description}")
        await send_panel(interaction, card, view, edit=True)

    async def select_functional_profile(self, interaction, owner, code, mode):
        if not document_access(interaction):
            return await respond(interaction, DENIED)
        profiles = valid_profiles(await self.store.read(), owner)
        view = DocumentView(interaction.user.id)
        for key, profile in profiles.items():
            _, slot = owner_and_slot(key)
            button = discord.ui.Button(label=f"Personagem {slot} • {text_value(profile.get('nome') or 'RG', 48)}", emoji="🪪")
            button.callback = lambda i, uid=key, rg=profile["numero"]: self.open_functional_form(
                i, owner, code, uid, rg, mode,
            )
            view.add_item(button)
        back = discord.ui.Button(label="Voltar", emoji="↩️")
        back.callback = lambda i: self.select_institution(i, owner, mode)
        view.add_item(back)
        description = "Selecione o RG para o vínculo institucional." if profiles else "Nenhum RG aprovado para este membro."
        card = document_panel("👤 Selecionar personagem", f"**Etapa 3 • RG**\n**Instituição:** {INSTITUTIONS[code][1]}\n{description}")
        await send_panel(interaction, card, view, edit=True)

    async def open_functional_form(self, interaction, owner, code, uid, number, mode):
        if not document_access(interaction):
            return await respond(interaction, DENIED)
        actor = interaction.user.id

        async def submit(i, fields):
            if i.user.id != actor or not document_access(i):
                raise CharacterError(DENIED)
            roles = await self.roles_for(i.guild, owner)
            author = str(i.user.id)
            note = fields["motivo"]
            result = await self.store.update(lambda state: register_functional(
                state, owner, roles, code, uid, number, author, note, issue=mode == "functional",
            ), backup="vinculo_funcional")
            if result:
                row, created = result
                if created:
                    await self.audit_change(i, row, "Emissão de funcional")
                card = document_panel("🪪 Funcional emitida" if created else "🪪 Funcional já registrada",
                                      f"**Titular:** <@{owner}>\n**Instituição:** {INSTITUTIONS[code][1]}\n"
                                      f"**RG:** `{number}` • **Protocolo:** `{row['id']}`\n"
                                      "O canal de funcionais é sincronizado automaticamente.")
            else:
                LOG.info("[DOCUMENTOS] Cadastro institucional | instituição=%s | autor=%s", code, author)
                card = document_panel("🗂️ Vínculo cadastrado",
                                      f"**Titular:** <@{owner}>\n**Instituição:** {INSTITUTIONS[code][1]}\n"
                                      f"**RG:** `{number}`\nUse **Emitir funcional** para concluir pelo painel.")
            await send_panel(i, card)

        title = "Emitir funcional" if mode == "functional" else "Cadastrar vínculo institucional"
        await interaction.response.send_modal(Form(title, (("motivo", "Justificativa", 250, 5),), submit))

    async def select_permit_profile(self, interaction, owner):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para emitir porte de RP.")
        profiles = valid_profiles(await self.store.read(), owner)
        card = document_panel("👤 Selecionar personagem",
                              f"**Titular:** <@{owner}>\nEscolha o RG aprovado." if profiles else "Nenhum RG aprovado.")
        view = DocumentView(interaction.user.id)
        for key, profile in profiles.items():
            _, slot = owner_and_slot(key)
            button = discord.ui.Button(label=f"Personagem {slot} • {text_value(profile.get('nome') or 'RG', 48)}", emoji="🪪")

            async def select(i, selected_key=key, rg=profile["numero"]):
                await self.open_issue_form(i, target=(selected_key, rg))

            button.callback = select
            view.add_item(button)
        button = discord.ui.Button(label="Voltar", emoji="↩️")
        button.callback = lambda i: self.lookup_documents(i, mode="issue", edit=True)
        view.add_item(button)
        await send_panel(interaction, card, view, edit=True)

    async def document_registry(self, interaction, owner, page=0, *, mode="list"):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para consultar documentos.")
        state = await self.store.read()
        keys = {slot_key(owner, slot): slot for slot in (1, 2)}
        matches = [(str(code), row) for code, row in state.get("documentos", {}).items()
                   if str(row.get("uid")) in keys and row.get("tipo") in {"porte", "funcional"}]
        if mode == "manage":
            profiles = valid_profiles(state, owner)
            matches = [(code, row) for code, row in matches
                       if (row["tipo"] == "porte" or row.get("v41Instituicao"))
                       and profiles.get(str(row["uid"]), {}).get("numero") == row["rg"]
                       and document_actions(row)]
        matches.sort(key=lambda entry: (entry[1].get("em") or 0, entry[0]), reverse=True)
        rows, page, last = paginate(matches, page, 8)
        card = document_panel("🗂️ Documentos registrados", f"**Titular:** <@{owner}> • **Página {page + 1}/{last + 1}**")
        lines = [f"**Personagem {keys[str(row['uid'])]}** • `{code}` • "
                 f"{'Identidade funcional' if row['tipo'] == 'funcional' else 'Porte RP'} • "
                 f"{NAMES.get(document_status(row), 'Indisponível')}" for code, row in rows]
        card.add_field(name="Cadastros", value="\n".join(lines) or "Nenhum documento encontrado.", inline=False)
        if mode == "list" and page == 0:
            choices = state.get("v41Institucional", {}).get(str(owner), {}).get("escolhas", {})
            bindings = [f"**{INSTITUTIONS[code][1]}** • Personagem {keys[str(link['uid'])]} • RG `{link['rg']}`"
                        for code, link in choices.items() if code in INSTITUTIONS and str(link.get("uid")) in keys]
            if bindings:
                card.add_field(name="🔗 Vínculos institucionais", value="\n".join(bindings), inline=False)
        view = DocumentView(interaction.user.id)

        if mode == "manage" and rows:
            menu = discord.ui.Select(placeholder="Selecione o documento", options=[
                discord.SelectOption(label=code[:100], value=code,
                                     description=f"Personagem {keys[str(row['uid'])]} • {row['tipo'].capitalize()}")
                for code, row in rows
            ])

            async def select(i):
                await self.document_actions_panel(i, menu.values[0])

            menu.callback = select
            view.add_item(menu)

        def button(label, callback):
            emoji = {"Anterior": "⬅️", "Próxima": "➡️", "Escolher outro titular": "👤"}[label]
            item = discord.ui.Button(label=label, emoji=emoji)
            item.callback = callback
            view.add_item(item)

        if page:
            button("Anterior", lambda i: self.document_registry(i, owner, page - 1, mode=mode))
        if page < last:
            button("Próxima", lambda i: self.document_registry(i, owner, page + 1, mode=mode))
        button("Escolher outro titular", lambda i: self.lookup_documents(i, mode=mode, edit=True))
        await send_panel(interaction, card, view, edit=True)

    async def document_actions_panel(self, interaction, code):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para alterar documentos.")
        row = (await self.store.read()).get("documentos", {}).get(code)
        if not row or row.get("tipo") not in {"porte", "funcional"}:
            return await respond(interaction, "Documento indisponível.")
        card = document_panel("⚙️ Gerenciar documento", f"**Protocolo:** `{code}` • **RG:** `{row['rg']}`")
        if row["tipo"] == "porte" and (models := permit_models_text(row)):
            card.add_field(name="Modelos autorizados no RP", value=models, inline=False)
        view = DocumentView(interaction.user.id)
        for action in document_actions(row):
            button = discord.ui.Button(label=action.capitalize(),
                                       emoji={"suspender": "⏸️", "reativar": "▶️", "revogar": "↩️", "renovar": "🔄"}[action], style=(
                discord.ButtonStyle.danger if action == "revogar" else discord.ButtonStyle.secondary
            ))

            async def select(i, operation=action):
                await self.open_manage_form(i, selected=(code, operation))

            button.callback = select
            view.add_item(button)
        await send_panel(interaction, card, view, edit=True)

    async def open_issue_form(self, interaction, *, target=None):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para emitir porte de RP.")
        model_select = discord.ui.Select(
            placeholder="Selecione um ou os dois modelos", min_values=1, max_values=len(PERMIT_MODELS), required=True,
            options=[discord.SelectOption(label=name, value=code) for code, name in PERMIT_MODELS.items()],
        )

        async def issue(i, fields):
            if not document_access(i):
                raise CharacterError("Sem autorização para emitir porte de RP.")
            selected = model_select.values
            models = [code for code in PERMIT_MODELS if code in selected]
            if not models or len(models) != len(selected):
                raise CharacterError("Selecione um ou os dois modelos disponíveis para o porte RP.")
            if target:
                key, expected = target
            else:
                raw = fields["titular"].split()
                if len(raw) != 2 or not raw[0].isdigit() or raw[1] not in {"1", "2"}:
                    raise CharacterError("Informe o ID do Discord seguido do número do personagem.")
                key, expected = slot_key(int(raw[0]), int(raw[1])), None
            days = int(fields["dias"]) if fields["dias"].isdigit() else 0
            if not 1 <= days <= 3650:
                raise CharacterError("Informe validade entre 1 e 3650 dias.")
            def add(data):
                rg = data["rgs"].get(key)
                if not eligible(rg) or expected is not None and rg["numero"] != expected:
                    raise CharacterError("Selecione um RG aprovado e atual do personagem.")

                docs = data.setdefault("documentos", {})
                if any(str(doc.get("uid")) == key and doc.get("rg") == rg["numero"] and doc.get("tipo") == "porte"
                       and document_status(doc) in {"ativo", "suspenso"} for doc in docs.values()):
                    raise CharacterError("Já existe porte vigente para esse RG.")
                code = "PORTE-" + uuid4().hex[:10].upper()
                now = timestamp()
                row = dict(id=code, tipo="porte", uid=key, rg=rg["numero"], nome=rg["nome"], em=now,
                           validade=now + days * 86_400_000, status="ativo", emissor=str(i.user.id),
                           motivo=fields["motivo"], armas=models, historico=[])
                add_event(row, "emissão", fields["motivo"])
                row["historico"][-1]["autor"] = str(i.user.id)
                docs[code] = row
                return row
            row = await self.store.update(add)
            await self.audit_change(i, row, "Emissão de porte RP")
            await send_panel(i, embed_card(
                section="Registro institucional", title="Porte RP emitido", protocol=row["id"],
                description=f"**RG** `{row['rg']}`\n**Validade** {format_date(row['validade'])}\n"
                            f"**Modelos autorizados no RP** {permit_models_text(row)}",
            ))
        fields = [("dias", "Validade em dias", 4, 1), ("motivo", "Fundamentação RP", 250, 5)]
        if not target:
            fields.insert(0, ("titular", "ID do Discord e personagem (1 ou 2)", 30, 17))
        form = Form("Emitir porte de RP", fields, issue)
        form.add_item(discord.ui.Label(text="Modelos autorizados no RP", component=model_select))
        await interaction.response.send_modal(form)

    async def open_manage_form(self, interaction, *, selected=None):
        if not document_access(interaction):
            return await respond(interaction, "Sem autorização para alterar documentos.")

        async def manage(i, fields):
            code, action = selected or (fields["codigo"].upper(), fields["acao"].lower())
            if action not in {"suspender", "reativar", "revogar", "renovar"}:
                raise CharacterError("Ação inválida. Use suspender, reativar, revogar ou renovar.")
            value = fields.get("dias", "")
            days = int(value) if value.isdigit() else 0
            if action == "renovar" and not 1 <= days <= 3650:
                raise CharacterError("A renovação exige de 1 a 3650 dias.")
            def change(data):
                row = data.get("documentos", {}).get(code)
                if not row:
                    raise CharacterError("Documento não encontrado.")
                kind = row.get("tipo")
                if (kind != "porte" and (kind != "funcional" or not row.get("v41Instituicao"))
                    or not document_access(i)):
                    raise CharacterError("Documento histórico ou sem autorização.")
                rg = data["rgs"].get(str(row["uid"]))
                if not eligible(rg) or rg["numero"] != row["rg"]:
                    raise CharacterError("RG substituído; documento preservado.")
                same = [doc for doc in data.get("documentos", {}).values()
                        if (str(doc.get("uid")), doc.get("rg"), doc.get("tipo"), doc.get("v41Instituicao"))
                        == (str(row["uid"]), row["rg"], kind, row.get("v41Instituicao"))
                        and not doc.get("arquivadoEm")]
                if any((doc.get("em") or 0) > (row.get("em") or 0) for doc in same):
                    raise CharacterError("Este documento tem uma emissão mais recente.")
                if action not in document_actions(row) or days > 3650:
                    raise CharacterError("Ação ou prazo indisponível para este documento.")
                now = timestamp()
                if action == "suspender":
                    row.update(status="suspenso", suspensoAte=now + days*86_400_000 if days else None)
                elif action == "reativar":
                    row.update(status="ativo", suspensoAte=None)
                elif action == "revogar":
                    row.update(status="revogado", revogadoEm=now)
                else:
                    row.update(status="ativo", validade=now + days*86_400_000)
                add_event(row, action, fields["motivo"])
                row["historico"][-1]["autor"] = str(i.user.id)
                return row
            row = await self.store.update(change, backup="documentos")
            await self.audit_change(i, row, action)
            await send_panel(i, embed_card(
                section="Registro institucional", title="Documento atualizado", protocol=row["id"],
                description=f"Situação: **{NAMES.get(document_status(row), 'Indisponível')}**",
            ))
        fields = [("motivo", "Justificativa", 250, 5)]
        if not selected:
            fields[:0] = [("codigo", "ID do documento", 40, 1),
                          ("acao", "Suspender, reativar, revogar ou renovar", 15, 1)]
        if not selected or selected[1] in {"suspender", "renovar"}:
            fields.insert(len(fields) - 1, ("dias", "Dias (0 para suspensão sem prazo)", 4, 1))
        await interaction.response.send_modal(Form("Gerenciar documento", fields, manage))

    async def audit_change(self, interaction, row, action):
        LOG.info("[DOCUMENTOS] %s | protocolo=%s | autor=%s", action, row["id"], interaction.user.id)
        if police := self.bot.get_cog("Police"):
            await police.audit(interaction, f"Documento RP • {action}", {"uid": row["uid"], "id": row["id"]})
