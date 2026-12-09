"""Download Discord evidence with bounded memory and keep the received bytes."""

from dataclasses import dataclass
from tempfile import TemporaryFile
from typing import BinaryIO
from urllib.parse import urlsplit

import aiohttp

from ..runtime_logging import LOG

CDN_HOSTS = {"cdn.discordapp.com", "media.discordapp.net"}


@dataclass
class EvidenceFile:
    name: str
    size: int
    data: BinaryIO


async def download_evidence(session, attachment, name):
    sources = dict.fromkeys((attachment.url, getattr(attachment, "proxy_url", None)))
    for url in sources:
        if not url:
            continue
        parsed = urlsplit(url)
        if (parsed.scheme != "https" or parsed.netloc not in CDN_HOSTS
                or not parsed.path.startswith("/attachments/")):
            continue
        output = TemporaryFile()
        keep = False
        try:
            async with session.get(url, allow_redirects=False) as response:
                if response.status != 200:
                    LOG.warning("[DISCIPLINA] Download de prova recusado | anexo=%s | HTTP=%s",
                                attachment.id, response.status)
                    continue
                async for chunk in response.content.iter_chunked(256 * 1024):
                    output.write(chunk)
            size = output.tell()
            if size == 0:
                LOG.warning("[DISCIPLINA] Prova vazia | anexo=%s", attachment.id)
                continue
            if size != attachment.size:
                LOG.info("[DISCIPLINA] Prova recebida com tamanho divergente | anexo=%s | declarado=%s | recebido=%s",
                         attachment.id, attachment.size, size)
            output.seek(0)
            keep = True
            return EvidenceFile(name, size, output)
        except (aiohttp.ClientError, TimeoutError) as error:
            LOG.warning("[DISCIPLINA] Falha no download da prova | anexo=%s | erro=%s",
                        attachment.id, type(error).__name__)
        finally:
            if not keep:
                output.close()
    return None
