import copy
import unittest
from unittest.mock import patch

from python_bot.cogs.rg_photo import DEADLINE_MS, RGPhoto, campaign_entry, owner_and_slot, slot_key
from python_bot.cogs.ssu import SSU, parse_hours, tally


class MemoryStore:
    def __init__(self, state):
        self.state = copy.deepcopy(state)
        self.backups = []
        self.removed = []

    async def read(self):
        return copy.deepcopy(self.state)

    async def update(self, mutate, *, backup=None):
        next_state = copy.deepcopy(self.state)
        result = mutate(next_state)
        if backup:
            self.backups.append(copy.deepcopy(self.state))
        self.state = next_state
        return result

    async def remove_attachment(self, key):
        self.removed.append(key)


class CogTests(unittest.IsolatedAsyncioTestCase):
    def test_existing_command_names_and_vote_formats(self):
        self.assertEqual([cmd.name for cmd in RGPhoto.__cog_app_commands__], ["rg"])
        self.assertEqual([cmd.name for cmd in SSU.__cog_app_commands__], ["ssu", "votacao"])
        self.assertEqual(parse_hours("13 17h30, 13:00"), ["13:00", "17:30"])
        self.assertEqual(parse_hours(None), ["13:00", "17:30", "18:30"])
        self.assertIsNone(parse_hours("25:15"))
        self.assertIsNone(parse_hours("13 14 15 16"))
        self.assertEqual(tally(["13:00", "17:30"], [{0}, {0, 1}, {1}]), ([1, 1], 1))

    async def test_expiry_removes_only_matching_unapproved_rg(self):
        owner = 111111111111111111
        approved = slot_key(owner, 1)
        unapproved = slot_key(owner, 2)
        replacement = "222222222222222222"
        self.assertEqual(owner_and_slot(unapproved), (owner, 2))
        initial = {
            "rgs": {
                approved: {"numero": "A"},
                unapproved: {"numero": "B"},
                replacement: {"numero": "NEW"},
            },
            "campanhaFotoRG": {"entries": {
                approved: {"numero": "A", "status": "aprovado"},
                unapproved: {"numero": "B", "status": "pendente", "photoId": "rg:pending"},
                replacement: {"numero": "OLD", "status": "aguardando"},
            }},
            "disciplina": {"registros": {"1": {"alvo": unapproved}}},
            "economia": {"contas": {unapproved: {"saldo": 300}}},
        }
        store = MemoryStore(initial)
        cog = RGPhoto(None, store)
        self.assertIsNotNone(campaign_entry(initial, unapproved))
        self.assertIsNone(campaign_entry(initial, replacement))
        with patch("python_bot.cogs.rg_photo.timestamp", return_value=DEADLINE_MS - 1):
            await cog.expire()
        self.assertEqual(store.state, initial)
        with patch("python_bot.cogs.rg_photo.timestamp", return_value=DEADLINE_MS):
            await cog.expire()
            await cog.expire()
        self.assertEqual(set(store.state["rgs"]), {approved, replacement})
        self.assertEqual(store.state["disciplina"], initial["disciplina"])
        self.assertEqual(store.state["economia"], initial["economia"])
        self.assertEqual(store.backups, [initial])
        self.assertEqual(store.removed, ["rg:pending"])

    async def test_database_without_campaign_does_not_purge_retroactively(self):
        initial = {"rgs": {"111111111111111111": {"numero": "A"}}}
        store = MemoryStore(initial)
        with patch("python_bot.cogs.rg_photo.timestamp", return_value=DEADLINE_MS + 1):
            await RGPhoto(None, store).expire()
        self.assertEqual(store.state, initial)
        self.assertFalse(store.backups)
