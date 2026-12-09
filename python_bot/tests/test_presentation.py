import logging
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from main import GBRPBot, GUILD
from python_bot.cogs.discipline import punishment_card
from python_bot.presentation import COMMUNITY, embed_card
from python_bot.runtime_logging import ConsoleFormatter, interaction_failure


class PresentationTests(unittest.IsolatedAsyncioTestCase):
    def test_embed_has_brand_header_and_respects_description_limit(self):
        card = embed_card(section="Identidade civil", title="RG", protocol="RG-01", description="x" * 6000)
        self.assertIn("[IDENTIDADE CIVIL] • RG-01", card.description)
        self.assertIn(COMMUNITY, card.footer.text)
        self.assertEqual(len(card.description), 4096)
        self.assertIsNotNone(card.colour)

    def test_punishment_layout_has_protocol_and_status_fields(self):
        card = punishment_card(dict(id="PUN-0039", estado="ativa", tipo="banimento", criadoEm=1922630400000,
                                    alvo="111111111111111111", responsavel="222222222222222222",
                                    motivo="Registro RP", evidencias=["https://example.com/prova"]))
        self.assertEqual(card.title, "⚖️ PUNIÇÃO DISCIPLINAR • PUN-0039")
        fields = {field.name: field.value for field in card.fields}
        self.assertEqual(fields["📌 Situação"], "**ATIVA**")
        self.assertIn("<t:1922630400:f>", fields["📅 Aplicada em"])
        self.assertIn("Visualizar prova", fields["📎 Provas"])

    def test_logs_mask_urls_passwords_and_token(self):
        formatter = ConsoleFormatter({"DISCORD_TOKEN": "secret-discord-token",
                                      "DATABASE_URL": "mysql://gbrp:db%40password@db.discloud:3306/zebra"})
        record = logging.LogRecord("GBRP", logging.ERROR, __file__, 1,
            "Falhou mysql://gbrp:db%40password@db.discloud:3306/zebra e db@password, token secret-discord-token",
            (), None)
        output = formatter.format(record)
        self.assertIn("[ERROR] GBRP", output)
        for secret in ("db%40password", "db@password", "secret-discord-token"):
            self.assertNotIn(secret, output)

    async def test_interaction_failure_records_protocol_and_returns_private_error(self):
        response = SimpleNamespace(is_done=lambda: False, send_message=AsyncMock())
        ctx = SimpleNamespace(id=12345, guild_id=GUILD.id, channel_id=987, response=response)
        with self.assertLogs("GBRP", level="ERROR") as logs:
            await interaction_failure(ctx, RuntimeError("falha de teste"), "/rg")
        self.assertIn("interação=12345", "\n".join(logs.output))
        response.send_message.assert_awaited_once_with(
            "Não foi possível concluir esta ação. Protocolo: `12345`.", ephemeral=True,
        )

    def test_client_has_no_voice_intent(self):
        self.assertFalse(GBRPBot(None).intents.voice_states)
