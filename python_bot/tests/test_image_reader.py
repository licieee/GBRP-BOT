import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from python_bot.cogs.image_reader import ImageReader
from python_bot.config import DEVELOPER_ID


class ImageReaderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cog = ImageReader(None, None)
        self.attachment = SimpleNamespace(
            filename="foto.png", content_type="image/png", size=30, read=AsyncMock(return_value=b"fake image"),
        )
        self.ctx = SimpleNamespace(
            author=SimpleNamespace(id=DEVELOPER_ID),
            message=SimpleNamespace(attachments=[self.attachment], reference=None),
            channel=SimpleNamespace(fetch_message=AsyncMock()),
            reply=AsyncMock(), typing=MagicMock(),
        )

    async def test_non_developer_cannot_run_command(self):
        self.ctx.author.id = 1
        await ImageReader.read_image.callback(self.cog, self.ctx)
        self.attachment.read.assert_not_awaited()
        self.ctx.reply.assert_not_awaited()

    async def test_transcribes_attached_image_and_disables_mentions(self):
        with patch("python_bot.cogs.image_reader.transcribe", AsyncMock(return_value="Atenção @everyone.")) as ocr:
            await ImageReader.read_image.callback(self.cog, self.ctx)
        ocr.assert_awaited_once_with(b"fake image")
        args, options = self.ctx.reply.await_args
        self.assertIn("Atenção @everyone.", args[0])
        self.assertFalse(options["mention_author"])
        self.assertEqual(options["allowed_mentions"].to_dict(), {"parse": []})

    async def test_reads_replied_attachment_and_sends_long_output_as_text_file(self):
        self.ctx.message.attachments.clear()
        self.ctx.message.reference = SimpleNamespace(message_id=42, resolved=None)
        self.ctx.channel.fetch_message.return_value = SimpleNamespace(attachments=[self.attachment])
        text = "Texto longo em português. " * 150

        async def inspect_file(*_, file, **kwargs):
            self.assertEqual(file.filename, "transcricao.txt")
            self.assertEqual(file.fp.read().decode("utf-8"), text)

        self.ctx.reply.side_effect = inspect_file
        with patch("python_bot.cogs.image_reader.transcribe", AsyncMock(return_value=text)):
            await ImageReader.read_image.callback(self.cog, self.ctx)
        self.ctx.channel.fetch_message.assert_awaited_once_with(42)
        self.ctx.reply.assert_awaited_once()
