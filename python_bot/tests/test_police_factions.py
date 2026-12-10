import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord

from python_bot.cogs.bank_hub import BankHub
from python_bot.cogs.bank_operations import start_conversion, tick
from python_bot.cogs.economy import ECON_ADMIN, FACTION, PC
from python_bot.cogs.police import Police, ROLES, police_access, publication_markers, record_for
from python_bot.cogs.police_views import PoliceSession
from python_bot.cogs.rg import CharacterError
from python_bot.cogs.rg_photo import slot_key, timestamp
from python_bot.config import GUILD_ID
from python_bot.tests.test_cogs import MemoryStore

OWNER = 111111111111111111
OFFICER = 222222222222222222
OTHER = 333333333333333333
FIRST = slot_key(OWNER, 1)
SECOND = slot_key(OWNER, 2)


def interaction(*, actor=OFFICER, roles=ROLES, message=True):
    response = SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock(), edit_message=AsyncMock(),
                               send_modal=AsyncMock(), type=None)
    response.is_done = lambda: bool(response.defer.await_count)
    return SimpleNamespace(id=id(response), user=SimpleNamespace(id=actor, roles=[SimpleNamespace(id=r) for r in roles]),
                           guild_id=GUILD_ID, channel_id=123, response=response,
                           message=SimpleNamespace(flags=discord.MessageFlags(components_v2=True)) if message else None,
                           followup=SimpleNamespace(send=AsyncMock()), edit_original_response=AsyncMock())


def output(i):
    for call in (i.edit_original_response, i.response.edit_message, i.response.send_message):
        if call.await_count:
            return call.await_args.kwargs["view"]
    raise AssertionError("Painel ausente")


def button(card, label):
    return next(x for x in card.walk_children() if getattr(x, "label", None) == label)


def texts(card):
    return "\n".join(x.content for x in card.walk_children() if isinstance(x, discord.ui.TextDisplay))


def record(code, key, rg, kind="multa", *, description="Infração registrada em RP", stamp=1760000000):
    return dict(id=code, uid=key, rg_numero=rg, tipo=kind, situacao="ativo", descricao=description,
                criado_em=stamp, autor_id=str(OFFICER), valor_centavos=2000 if kind == "multa" else None,
                mensagem_id=None)


class PolicePanelsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        state = {"rgs": {FIRST: dict(numero="RG-A", nome="Primeiro Personagem"),
                         SECOND: dict(numero="RG-B", nome="Segundo Personagem")},
                 "documentos": {"suspenso": dict(uid=SECOND, rg="RG-B", tipo="funcional", status="suspenso",
                                                instituicao="Polícia Civil", em=1000),
                                "velho": dict(uid=SECOND, rg="RG-ANTIGO", tipo="porte", status="ativo", em=2000)},
                 "policial": {"registros": {"POL000001": record("POL000001", FIRST, "RG-A"),
                                            "POL000002": record("POL000002", SECOND, "RG-B", "bo")}}}
        self.store = MemoryStore(state)
        self.cog = Police(None, self.store)
        self.session = PoliceSession(OFFICER, police_access)

    async def test_slash_selects_character_and_uses_v2_private_overview(self):
        entry = interaction(message=False)
        await self.cog.dashboard(entry)
        entry.response.send_message.assert_awaited_once()
        self.assertTrue(entry.response.send_message.await_args.kwargs["ephemeral"])
        dashboard = output(entry)
        self.assertEqual(dashboard.to_components()[0]["accent_color"], 0x0759A1)
        self.assertEqual({item.label for item in dashboard.walk_children() if isinstance(item, discord.ui.Button)}, {
            "Consultar histórico", "Registrar ocorrência", "Editar registro", "Excluir registro",
            "Sincronizar publicação", "Procurados e mandados", "Inteligência financeira",
        })
        search = interaction()
        await button(dashboard, "Consultar histórico").callback(search)
        select = next(item for item in output(search).walk_children() if isinstance(item, discord.ui.UserSelect))
        select._values = [SimpleNamespace(id=OWNER)]
        i = interaction()
        await select.callback(i)
        card = output(i)
        self.assertEqual(card.to_components()[0]["accent_color"], 0x0759A1)
        self.assertIn("Selecione o personagem", texts(card))
        j = interaction()
        await button(card, "Personagem 2 • Segundo Personagem").callback(j)
        detail = output(j)
        t = texts(detail)
        self.assertIn("RG-B", t)
        self.assertIn("Boletins de ocorrência `1`", t)
        self.assertIn("Suspensa", t)
        self.assertNotIn("RG-A", t)
        self.assertNotIn("RG-ANTIGO", t)
        self.assertNotIn("POL000002", t)
        self.assertEqual(self.store.state["policial"]["logs_pendentes"][0]["alvo_id"], SECOND)
        k = interaction()
        await button(detail, "Documentos").callback(k)
        self.assertIn("Polícia Civil", texts(output(k)))

    async def test_register_includes_all_types_and_finance_keeps_its_roles(self):
        entry = interaction(message=False)
        await self.cog.dashboard(entry)
        search = interaction()
        await button(output(entry), "Registrar ocorrência").callback(search)
        select = next(item for item in output(search).walk_children() if isinstance(item, discord.ui.UserSelect))
        select._values = [SimpleNamespace(id=OWNER)]
        step = interaction()
        await select.callback(step)
        kinds = next(item for item in output(step).walk_children() if isinstance(item, discord.ui.Select))
        self.assertEqual({opt.value for opt in kinds.options}, {"bo", "multa", "prisao", "mandado", "antecedente", "procurado"})
        kinds._values = ["multa"]
        character = interaction()
        await kinds.callback(character)
        form = interaction()
        await button(output(character), "Personagem 1 • Primeiro Personagem").callback(form)
        self.assertIn("Multa", texts(output(form)))

        bm = interaction(roles={1529988637956112574}, message=False)
        await self.cog.dashboard(bm)
        self.assertFalse(any(getattr(item, "label", "") == "Inteligência financeira" for item in output(bm).walk_children()))
        admin = interaction(roles=ECON_ADMIN, message=False)
        await self.cog.dashboard(admin)
        self.assertEqual([item.label for item in output(admin).walk_children() if isinstance(item, discord.ui.Button)],
                         ["Inteligência financeira"])
        delegate = SimpleNamespace(police_panel=AsyncMock())
        self.cog.bot = SimpleNamespace(get_cog=lambda name: delegate if name == "Economy" else None)
        request = interaction(roles={PC})
        await button(output(entry), "Inteligência financeira").callback(request)
        delegate.police_panel.assert_awaited_once_with(request, back=self.cog.dashboard)

    async def test_pages_hide_codes_and_reject_cross_character_selection(self):
        data = self.store.state
        for n in range(3, 32):
            code = f"POL{n:06d}"
            data["policial"]["registros"][code] = record(code, FIRST, "RG-A", stamp=1760000000+n)
        i = interaction()
        await self.cog.record_list(i, self.session, FIRST, "RG-A", "edit", 0, None)
        card = output(i)
        select = next(x for x in card.walk_children() if isinstance(x, discord.ui.Select))
        self.assertEqual(len(select.options), 25)
        self.assertTrue(all("POL" not in opt.label and "—" in opt.label for opt in select.options))
        self.assertTrue(select.options[0].value.startswith("POL"))
        select._values = ["POL000002"]
        with self.assertRaisesRegex(CharacterError, "página"):
            await select.callback(interaction())
        select._values = [select.options[0].value]
        with self.assertRaisesRegex(CharacterError, "restrito"):
            await select.callback(interaction(roles=()))
        j = interaction()
        await button(card, "Próxima").callback(j)
        next_view = output(j)
        self.assertEqual(len(next(x for x in next_view.walk_children() if isinstance(x, discord.ui.Select)).options), 5)
        self.assertNotEqual(button(card, "Atualizar").custom_id, button(next_view, "Atualizar").custom_id)

    async def test_delete_uses_reason_and_confirmation_preserving_backup(self):
        i = interaction()
        await self.cog.record_list(i, self.session, FIRST, "RG-A", "delete", 0, None)
        panel = output(i)
        select = next(x for x in panel.walk_children() if isinstance(x, discord.ui.Select))
        select._values = ["POL000001"]
        j = interaction()
        await select.callback(j)
        modal = j.response.send_modal.await_args.args[0]
        modal.reason._value = "Registro lançado em duplicidade"
        form = interaction()
        await modal.on_submit(form)
        preview = output(form)
        self.assertIn("duplicidade", texts(preview))
        self.assertIn("POL000001", self.store.state["policial"]["registros"])
        await button(preview, "Confirmar exclusão").callback(interaction())
        self.assertNotIn("POL000001", self.store.state["policial"]["registros"])
        self.assertIn("POL000002", self.store.state["policial"]["registros"])
        self.assertEqual(self.store.backups[0]["policial"]["registros"]["POL000001"]["uid"], FIRST)
        self.assertIn("duplicidade", self.store.state["policial"]["logs_pendentes"][-1]["detalhes"])

    async def test_existing_publication_is_converted_and_recovered_without_public_code(self):
        post = SimpleNamespace(author=SimpleNamespace(id=77), id=1234, flags=discord.MessageFlags(),
                               embeds=[discord.Embed().set_footer(text="Gramado RP • POL000001 • registro de personagem")],
                               components=[], attachments=[], edit=AsyncMock())
        async def history(*, limit):
            yield post

        channel = SimpleNamespace(history=history, fetch_message=AsyncMock(return_value=post), send=AsyncMock())
        self.cog.bot = SimpleNamespace(user=post.author, fetch_channel=AsyncMock(return_value=channel))
        self.assertTrue(await self.cog.try_publish("POL000001", target=(FIRST, "RG-A")))
        self.assertEqual(record_for(self.store.state, "POL000001")[0]["mensagem_id"], "1234")
        prepared = post.edit.await_args.kwargs
        self.assertEqual(prepared["embeds"], [])
        self.assertNotIn("POL000001", texts(prepared["view"]))
        top, footer = publication_markers("POL000001")
        self.assertEqual(prepared["view"].to_components()[0]["id"], top)
        self.assertEqual(prepared["view"].footer.id, footer)

        # Without a stored message ID the Components V2 metadata still recovers the same post.
        self.store.state["policial"]["registros"]["POL000001"]["mensagem_id"] = None
        post.flags = discord.MessageFlags(components_v2=True)
        post.embeds = []
        post.components = [SimpleNamespace(type=discord.ComponentType.container, id=top, children=[
            SimpleNamespace(type=discord.ComponentType.text_display, id=footer),
        ])]
        self.assertTrue(await self.cog.try_publish("POL000001", target=(FIRST, "RG-A")))
        channel.send.assert_not_awaited()
        self.assertEqual(post.edit.await_count, 2)


class FactionPanelsTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = MemoryStore({
            "rgs": {FIRST: dict(numero="RG-A", nome="Primeiro Personagem"),
                    SECOND: dict(numero="RG-B", nome="Segundo Personagem"),
                    str(OTHER): dict(numero="RG-C", nome="Outro Titular")},
            "economia": {"contas": {
                FIRST: dict(numero="ACC-A", rg="RG-A", nome="Primeiro Personagem", sujo=10_000, saldo=100_000),
                SECOND: dict(numero="ACC-B", rg="RG-B", nome="Segundo Personagem", sujo=3000, saldo=100_000),
                str(OTHER): dict(numero="ACC-C", rg="RG-C", nome="Outro Titular", sujo=88800, saldo=20_000),
            }, "lavagens": {}, "empresas": {
                "EMP-1": dict(id="EMP-1", owner=str(OWNER), nome="Empresa RP", saldo=0),
            }},
        })
        self.hub = BankHub(SimpleNamespace(store=self.store, bot=None, audit=AsyncMock()))
        self.admin = next(iter(ECON_ADMIN))

    def faction_interaction(self, role=FACTION):
        return interaction(actor=OWNER, roles=(role,))

    async def test_faction_command_has_no_administrative_listing_or_cross_account_access(self):
        staff = self.faction_interaction(self.admin)
        await self.hub.faction_characters(staff)
        self.assertIn("/painel banco staff", texts(output(staff)))
        self.assertIn(f"<@&{FACTION}>", texts(output(staff)))
        self.assertEqual(output(staff).to_components()[0]["accent_color"], 0x753B4A)
        self.assertNotIn("Outro Titular", texts(output(staff)))
        dual = interaction(actor=OWNER, roles=(FACTION, self.admin))
        await self.hub.faction_characters(dual)
        picker = output(dual)
        self.assertFalse(any(getattr(item, "label", None) == "Consultar carteiras" for item in picker.walk_children()))
        j = self.faction_interaction()
        await button(picker, "Personagem 2 • Segundo Personagem").callback(j)
        panel = texts(output(j))
        self.assertIn("R$ 30,00", panel)
        self.assertNotIn("R$ 100,00", panel)
        self.assertNotIn("Outro Titular", panel)
        with self.assertRaisesRegex(CharacterError, "outro personagem"):
            await self.hub.faction(self.faction_interaction(), str(OTHER), "ACC-C")
        with self.assertRaises(CharacterError):
            await self.hub.staff_accounts(self.faction_interaction(), faction=True)

    async def test_missing_account_and_removed_wallet_model(self):
        state = self.store.state
        del state["economia"]["contas"][FIRST]
        state["economia"]["contas"][SECOND]["carteiraFaccaoRemovidaEm"] = timestamp()
        i = self.faction_interaction()
        await self.hub.faction_characters(i)
        self.assertIn("removeu a carteira", texts(output(i)))
        del state["economia"]["contas"][SECOND]
        j = self.faction_interaction()
        await self.hub.faction_characters(j)
        self.assertIn("/banco consultar", texts(output(j)))
        self.assertEqual(set(self.store.state["economia"]["contas"]), {str(OTHER)})

    async def conversion_picker(self):
        home = self.faction_interaction()
        await self.hub.faction(home, FIRST, "ACC-A")
        picker = self.faction_interaction()
        await button(output(home), "Lavagem RP").callback(picker)
        return output(picker)

    async def test_conversion_picker_lists_only_active_owned_and_member_companies(self):
        self.store.state["economia"]["empresas"].update({
            "EMP-MEMBER": dict(id="EMP-MEMBER", owner=str(OTHER), nome="Alfa Transportes", membros=[OWNER], saldo=0),
            "EMP-OUTSIDE": dict(owner=str(OTHER), nome="Empresa externa", saldo=0),
            "EMP-SUSPENDED": dict(owner=str(OWNER), nome="Empresa suspensa", statusRp="suspensa", saldo=0),
        })
        picker = await self.conversion_picker()
        menu = next(item for item in picker.walk_children() if isinstance(item, discord.ui.Select))
        self.assertEqual([(option.label, option.description) for option in menu.options],
                         [("Alfa Transportes", "Membro"), ("Empresa RP", "Titular")])
        menu._values = [menu.options[0].value]
        selected = self.faction_interaction()
        await menu.callback(selected)
        modal = selected.response.send_modal.await_args.args[0]
        self.assertEqual(list(modal.fields), ["valor"])

        submitted = self.faction_interaction()
        await modal.callback(submitted, {"valor": "60,00"})
        self.assertIn("**Empresa** Alfa Transportes", texts(output(submitted)))
        self.assertIn("R$ 51,00", texts(output(submitted)))
        confirmed = self.faction_interaction()
        await button(output(submitted), "Confirmar").callback(confirmed)
        e = self.store.state["economia"]
        operation, = e["lavagens"].values()
        self.assertEqual((operation["empresa"], operation["empresaNome"], operation["valor"], operation["liquido"]),
                         ("EMP-MEMBER", "Alfa Transportes", 6000, 5100))
        self.assertEqual(e["contas"][FIRST]["sujo"], 4000)
        self.assertIn("**Empresa** Alfa Transportes", texts(output(confirmed)))

    async def test_conversion_rechecks_company_access_at_confirmation(self):
        company = self.store.state["economia"]["empresas"]["EMP-1"]
        company.update(owner=str(OTHER), membros=[str(OWNER)])
        picker = await self.conversion_picker()
        menu = next(item for item in picker.walk_children() if isinstance(item, discord.ui.Select))
        menu._values = [menu.options[0].value]
        selected = self.faction_interaction()
        await menu.callback(selected)
        modal = selected.response.send_modal.await_args.args[0]
        submitted = self.faction_interaction()
        await modal.callback(submitted, {"valor": "60,00"})
        company["membros"].clear()
        snapshot = deepcopy(self.store.state)
        confirmed = self.faction_interaction()
        await button(output(submitted), "Confirmar").callback(confirmed)
        self.assertIn("sem autorização", texts(output(confirmed)))
        self.assertEqual(self.store.state, snapshot)

        empty = await self.conversion_picker()
        self.assertIn("Nenhuma empresa ativa vinculada", texts(empty))
        self.assertFalse(any(isinstance(item, discord.ui.Select) for item in empty.walk_children()))

    async def test_pending_conversion_keeps_controls_and_history_personal(self):
        now = timestamp()
        job = start_conversion(self.store.state, FIRST, "ACC-A", "EMP-1", 6000, str(OWNER), now)
        state = self.store.state
        state["economia"]["lavagens"]["another"] = {**job, "id": "another", "uid": str(OTHER), "conta": "ACC-C",
                                                   "valor": 20_000, "liquido": 17_000}
        j = self.faction_interaction()
        await self.hub.faction(j, FIRST, "ACC-A")
        panel = output(j)
        self.assertTrue(button(panel, "Acompanhar operação"))
        self.assertFalse(any(getattr(item, "label", None) == "Nova operação" for item in panel.walk_children()))
        k = self.faction_interaction()
        await button(panel, "Histórico").callback(k)
        history = texts(output(k))
        self.assertIn("R$ 60,00", history)
        self.assertNotIn("R$ 200,00", history)
        self.assertNotIn(job["id"], history)
        with self.assertRaisesRegex(CharacterError, "processamento ativo"):
            start_conversion(state, FIRST, "ACC-A", "EMP-1", 100, str(OWNER), now)

    async def test_suspension_pauses_a_credit_and_resumes_exactly_once(self):
        state = self.store.state
        now = timestamp()
        row = start_conversion(state, FIRST, "ACC-A", "EMP-1", 6000, str(OWNER), now)
        suspension = dict(alvo=str(OWNER), tipo="suspensao", estado="ativa", prazoEm=now+1_200_000)
        state["disciplina"] = {"registros": {"a": suspension}}
        tick(state, now+900_000)
        self.assertEqual((row["status"], row["creditado"]), ("retido", 0))
        suspension["revogada"] = True
        tick(state, now+900_000)
        self.assertEqual((row["status"], row["creditado"]), ("concluido", 5100))
        snapshot = deepcopy(state["economia"]["contas"])
        tick(state, now+900_000)
        self.assertEqual(state["economia"]["contas"], snapshot)
