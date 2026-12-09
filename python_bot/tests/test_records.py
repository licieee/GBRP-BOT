import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord

from python_bot.cogs.discipline import disciplinary_access, visible_history
from python_bot.cogs.police import Police, PoliceModal, ROLES, fine_cents, police_access, record_for
from python_bot.cogs.police_views import PoliceSession
from python_bot.cogs.rg import CharacterError, PhotoFields, choose_slot, unique_cpf, unique_number, valid_birth
from python_bot.cogs.rg_photo import slot_key
from python_bot.config import GUILD_ID

OWNER = 111111111111111111
OFFICER = 222222222222222222


def fixture_store():
    data = {"rgs": {str(OWNER): {"numero": "RG-A", "nome": "Personagem A"}}, "policial": {"registros": {}}}
    store = SimpleNamespace()
    store.read = AsyncMock(side_effect=lambda: data)
    store.update = AsyncMock(side_effect=lambda mutate, **_: mutate(data))
    return store, data


def interaction(roles):
    return SimpleNamespace(
        user=SimpleNamespace(id=OFFICER, roles=[SimpleNamespace(id=role) for role in roles]),
        response=SimpleNamespace(defer=AsyncMock(), send_message=AsyncMock(), is_done=lambda: True),
        edit_original_response=AsyncMock(),
        guild_id=GUILD_ID, channel_id=333333333333333333,
    )


class RecordsTests(unittest.IsolatedAsyncioTestCase):
    def test_legacy_slots_and_rp_data_validation(self):
        first, second = slot_key(OWNER, 1), slot_key(OWNER, 2)
        data = {"rgs": {first: {"numero": "RG-A"}, second: {"numero": "RG-B"}}}
        self.assertEqual(choose_slot(data["rgs"], OWNER, 2), second)
        with self.assertRaises(CharacterError):
            choose_slot(data["rgs"], OWNER, None)
        self.assertEqual(valid_birth("25/03/1998"), "25/03/1998")
        with self.assertRaises(CharacterError):
            valid_birth("31/02/1998")
        self.assertRegex(unique_cpf(data), r"^\d{3}\.\d{3}\.\d{3}-\d{2}$")
        self.assertRegex(unique_number(data), r"^\d{2}\.\d{3}\.\d{3}-\d$")
        modal = PhotoFields(None, first, None, {})
        self.assertEqual(modal.to_dict()["components"][1]["component"]["type"], 19)

    def test_legacy_record_roles_and_currency(self):
        self.assertEqual(fine_cents("250,01"), 25001)
        for invalid in ("-50", "0,00", "50,001"):
            with self.assertRaises(CharacterError):
                fine_cents(invalid)
        self.assertTrue(police_access(interaction([1529990606506692678])))
        self.assertFalse(police_access(interaction([1517622790620975285])))
        self.assertTrue(disciplinary_access(interaction([1529658692004479127])))
        self.assertFalse(disciplinary_access(interaction([1531410607939649568])))

    async def test_police_form_writes_original_schema_and_audit(self):
        store, data = fixture_store()
        cog = Police(None, store)
        cog.try_publish = AsyncMock(return_value=True)
        session = PoliceSession(OFFICER, police_access)
        modal = PoliceModal(cog, session, str(OWNER), "RG-A", "multa")
        modal.fields["descricao"]._value = "Infração de trânsito RP"
        modal.fields["situacao"]._value = "ativo"
        modal.amount._value = "250,25"
        form = interaction(list(ROLES)[:1])
        await modal.on_submit(form)
        self.assertFalse(data["policial"]["registros"])
        card = form.edit_original_response.await_args.kwargs["view"]
        confirm = next(child for child in card.walk_children() if getattr(child, "label", None) == "Confirmar")
        await confirm.callback(interaction(list(ROLES)[:1]))
        with self.assertRaisesRegex(CharacterError, "encerrada"):
            await confirm.callback(interaction(list(ROLES)[:1]))
        self.assertEqual(len(data["policial"]["registros"]), 1)
        item, _ = record_for(data, "POL000001")
        self.assertEqual(item["uid"], str(OWNER))
        self.assertEqual(item["rg_numero"], "RG-A")
        self.assertEqual(item["valor_centavos"], 25025)
        self.assertEqual(data["policial"]["logs_pendentes"][0]["codigo"], item["id"])
        # Compatible with the existing JSON/MySQL serialization.
        self.assertEqual(json.loads(json.dumps(data))["policial"]["proximo_id"], 1)
        data["rgs"][str(OWNER)]["numero"] = "RG-B"
        with self.assertRaisesRegex(CharacterError, "RG antigo"):
            record_for(data, "POL000001")

    def test_discipline_history_is_scoped_to_the_requested_member(self):
        data = {
            "disciplina": {"registros": {
                "one": {"id": "one", "alvo": str(OWNER), "criadoEm": 1},
                "other": {"id": "other", "alvo": str(OFFICER), "criadoEm": 3},
                "two": {"id": "two", "alvo": OWNER, "criadoEm": 2},
            }},
            "punicoes": {str(OWNER): [{"motivo": "Registro anterior"}]},
        }
        rows, legacy = visible_history(data, OWNER)
        self.assertEqual([item["id"] for item in rows], ["two", "one"])
        self.assertEqual(legacy, [{"motivo": "Registro anterior"}])


class InstitutionalTests(unittest.TestCase):
    def test_functional_sync_preserves_sanctions_and_registration(self):
        from python_bot.cogs.documents import document_status, sync_member

        key = str(OWNER)
        data = {
            "rgs": {key: {"numero": "RP-1", "nome": "Personagem"}},
            "documentos": {"manual": {
                "id": "manual", "tipo": "funcional", "uid": key, "rg": "RP-1",
                "instituicao": "Polícia Civil", "em": 1, "status": "suspenso", "matricula": "PC-1",
            }},
        }
        sync_member(data, OWNER, {1529990606506692678})
        self.assertEqual(len(data["documentos"]), 1)
        document = data["documentos"]["manual"]
        self.assertEqual(document["matricula"], "PC-1")
        self.assertEqual(document_status(document), "suspenso")
        self.assertTrue(document["v41Vinculo"])
        sync_member(data, OWNER, set())
        self.assertEqual(document_status(document), "revogado")
        sync_member(data, OWNER, {1529990606506692678})
        self.assertEqual(document_status(document), "suspenso")

    def test_two_characters_require_a_binding(self):
        from python_bot.cogs.documents import sync_member

        data = {"rgs": {
            slot_key(OWNER, 1): {"numero": "RP-1", "nome": "Primeiro"},
            slot_key(OWNER, 2): {"numero": "RP-2", "nome": "Segundo"},
        }}
        sync_member(data, OWNER, {1529990606506692678})
        self.assertFalse(data["documentos"])
        self.assertEqual(data["v41Institucional"][str(OWNER)]["codigos"], ["PC"])
        self.assertFalse(data["v41Institucional"][str(OWNER)]["escolhas"])
