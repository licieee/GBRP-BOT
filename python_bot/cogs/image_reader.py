"""Transcribe images locally for the bot developer."""

import asyncio
import io
import os
from pathlib import Path

import discord
from discord.ext import commands
from PIL import Image, ImageOps

from ..config import DEVELOPER_ID
from ..runtime_logging import LOG

TESSDATA = Path(__file__).resolve().parents[1] / "ocr_data"
MAX_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 16_000_000
IMAGE_FORMATS = ("PNG", "JPEG", "WEBP", "GIF", "BMP", "TIFF")
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
NO_MENTIONS = discord.AllowedMentions.none()


class ImageReadError(Exception):
    pass


def image_attachment(message):
    return next((
        item for item in message.attachments
        if (item.content_type or "").startswith("image/") or Path(item.filename).suffix.lower() in IMAGE_EXTENSIONS
    ), None)


async def find_attachment(ctx):
    attachment = image_attachment(ctx.message)
    reference = ctx.message.reference
    if attachment or not reference or not reference.message_id:
        return attachment
    original = reference.resolved
    if not isinstance(original, discord.Message):
        original = await ctx.channel.fetch_message(reference.message_id)
    return image_attachment(original)


def prepare_image(data):
    try:
        with Image.open(io.BytesIO(data), formats=IMAGE_FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ImageReadError("A imagem excede 16 megapixels. Redimensione e envie novamente.")
            ImageOps.exif_transpose(image, in_place=True)
            image.thumbnail((3000, 3000))
            if image.has_transparency_data:
                rgba = image.convert("RGBA")
                page = Image.new("L", image.size, 255)
                page.paste(rgba.convert("L"), mask=rgba.getchannel("A"))
            else:
                page = image.convert("L")
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise ImageReadError("Não consegui abrir a imagem. Envie um arquivo PNG, JPEG ou WEBP válido.") from error
    with io.BytesIO() as output:
        page.save(output, format="PNG")
        return output.getvalue()


async def transcribe(data):
    page = await asyncio.to_thread(prepare_image, data)
    process = await asyncio.create_subprocess_exec(
        "tesseract", "stdin", "stdout", "--tessdata-dir", str(TESSDATA), "-l", "por+eng", "--psm", "3",
        env={"PATH": os.environ.get("PATH", os.defpath), "OMP_THREAD_LIMIT": "1"},
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        output, error = await asyncio.wait_for(process.communicate(page), timeout=20)
    except (TimeoutError, asyncio.CancelledError):
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await process.wait()
        raise
    if process.returncode:
        LOG.error("[OCR] Tesseract retornou código %s | %s", process.returncode, error.decode("utf-8", "replace")[:300])
        raise ImageReadError("O leitor não conseguiu processar essa imagem.")
    return output.decode("utf-8", "replace").strip()


class ImageReader(commands.Cog):
    def __init__(self, bot, store):
        self.lock = asyncio.Lock()

    @commands.command(name="ler", hidden=True)
    async def read_image(self, ctx: commands.Context):
        if ctx.author.id != DEVELOPER_ID:
            return
        if self.lock.locked():
            return await ctx.reply("Já estou lendo uma imagem. Tente novamente em instantes.", mention_author=False)
        async with self.lock:
            try:
                attachment = await find_attachment(ctx)
                if attachment is None:
                    raise ImageReadError("Use `$ler` com uma imagem anexada ou responda à mensagem com a imagem.")
                if attachment.size > MAX_BYTES:
                    raise ImageReadError("Envie uma imagem de até 12 MB.")
                async with ctx.typing():
                    data = await attachment.read()
                    if len(data) > MAX_BYTES:
                        raise ImageReadError("Envie uma imagem de até 12 MB.")
                    text = await transcribe(data)
            except ImageReadError as error:
                return await ctx.reply(str(error), mention_author=False)
            except discord.HTTPException:
                LOG.exception("[OCR] Falha ao carregar uma mensagem ou imagem do Discord.")
                return await ctx.reply("Não consegui acessar a imagem. Anexe o arquivo novamente.", mention_author=False)
            except TimeoutError:
                LOG.warning("[OCR] Tempo de reconhecimento excedido.")
                return await ctx.reply("A leitura demorou demais. Tente recortar a imagem na área com texto.", mention_author=False)
            except FileNotFoundError:
                LOG.exception("[OCR] Tesseract indisponível. Verifique APT=tesseract na Discloud.")
                return await ctx.reply("O leitor de imagens está indisponível neste momento.", mention_author=False)
            except Exception:
                LOG.exception("[OCR] Falha inesperada durante a transcrição.")
                return await ctx.reply("Não consegui transcrever esta imagem.", mention_author=False)
        if not text:
            return await ctx.reply("Não encontrei texto legível nessa imagem.", mention_author=False)
        if len(text.encode("utf-16-le")) <= 3700 and "```" not in text:
            await ctx.reply(f"**Texto da imagem**\n```\n{text}\n```", mention_author=False, allowed_mentions=NO_MENTIONS)
        else:
            with io.BytesIO(text.encode("utf-8")) as output:
                file = discord.File(output, filename="transcricao.txt")
                try:
                    await ctx.reply("**Texto da imagem**", file=file, mention_author=False, allowed_mentions=NO_MENTIONS)
                finally:
                    file.close()
