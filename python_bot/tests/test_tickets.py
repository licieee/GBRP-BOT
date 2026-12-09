import unittest

from python_bot.cogs.rg import CharacterError
from python_bot.cogs.tickets import TicketButton, channel_name, reserve_ticket, ticket_card

OWNER = "111111111111111111"


class TicketTests(unittest.TestCase):
    def test_names_use_category_prefix_and_safe_username(self):
        self.assertEqual(channel_name("denuncia", "Àrthur RP!", OWNER), "report-arthur-rp")
        self.assertEqual(channel_name("outros", "user", OWNER), "outros-user")
        self.assertEqual(channel_name("tecnico", "🎮", OWNER), f"suporte-{OWNER}")
        self.assertLessEqual(len(channel_name("apelacao", "word " * 50, OWNER)), 100)

    def test_limit_uses_existing_data_and_allows_other_categories(self):
        state = {"ticketsV42": {"next": 19, "items": {
            "19": {"id": "19", "owner": int(OWNER), "cat": "denuncia", "state": "closed"},
        }}}
        with self.assertRaisesRegex(CharacterError, "GBRP-0019"):
            reserve_ticket(state, OWNER, "denuncia", "Mesmo assunto")
        row = reserve_ticket(state, OWNER, "outros", "Outro assunto")
        self.assertEqual(row["id"], "20")
        with self.assertRaisesRegex(CharacterError, "GBRP-0020"):
            reserve_ticket(state, OWNER, "outros", "Envio simultâneo")
        row["state"] = "failed"
        self.assertEqual(reserve_ticket(state, OWNER, "outros", "Tentativa recuperada")["id"], "21")

    def test_opening_card_has_category_identity_and_staff_controls(self):
        row = reserve_ticket({}, OWNER, "denuncia", "Motivo da denúncia")
        row.update(state="open")
        card = ticket_card(row)
        self.assertIn("DENÚNCIAS", card.title)
        self.assertIn(f"`{OWNER}`", card.description)
        self.assertIn("prints ou vídeos", card.description)
        self.assertEqual({field.name: field.value for field in card.fields}["📄 Solicitação"], "Motivo da denúncia")
        resolved = ticket_card({**row, "state": "closed"})
        self.assertNotEqual(resolved.colour, card.colour)
        self.assertEqual(resolved.title, card.title)
        self.assertIsNotNone(card.timestamp)
        self.assertTrue(TicketButton("rename", row["id"]).item.custom_id.startswith("t42:rename:"))
