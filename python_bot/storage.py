"""Async MySQL storage compatible with the V46.1 Discloud tables."""

import asyncio
import hashlib
import json
import logging
import socket
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any, BinaryIO, TypeVar

from mysql.connector import Error, OperationalError, ProgrammingError, errorcode
from mysql.connector.aio import connect
from mysql.connector.errors import ReadTimeoutError, WriteTimeoutError

from .config import DatabaseSettings

T = TypeVar("T")
State = dict[str, Any]
ATTACHMENT_CHUNK = 1024 * 1024
STARTUP_CONNECTION_DELAYS = (0, 1, 3, 8, 15)
LOG = logging.getLogger(__name__)
CONNECTION_ERRORS = {
    errorcode.CR_CONNECTION_ERROR, errorcode.CR_CONN_HOST_ERROR, errorcode.CR_SERVER_GONE_ERROR,
    errorcode.CR_SERVER_LOST, errorcode.CR_SERVER_LOST_EXTENDED, errorcode.ER_CLIENT_INTERACTION_TIMEOUT,
}


class MySQLHostUnresolved(RuntimeError):
    pass


def connection_lost(error: BaseException) -> bool:
    return isinstance(error, (ConnectionError, MySQLHostUnresolved, ReadTimeoutError, WriteTimeoutError, TimeoutError)) or (
        isinstance(error, Error) and error.errno in CONNECTION_ERRORS
    ) or (
        isinstance(error, OperationalError) and error.msg.rstrip(".") == "MySQL Connection not available"
    )

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS gbrp_estado (
           id TINYINT UNSIGNED PRIMARY KEY, payload LONGBLOB NOT NULL
       ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS gbrp_anexos (
           id VARCHAR(100) CHARACTER SET ascii PRIMARY KEY, payload LONGBLOB NOT NULL
       ) ENGINE=InnoDB""",
    """CREATE TABLE IF NOT EXISTS gbrp_backups (
           id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
           criado TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
           motivo VARCHAR(30) NOT NULL, payload LONGBLOB NOT NULL
       ) ENGINE=InnoDB""",
)


def decode_state(payload: bytes) -> State:
    state = json.loads(payload.decode("utf-8-sig"))
    if not isinstance(state, dict) or not isinstance(state.get("rgs"), dict):
        raise ValueError("Estado inválido: seção rgs ausente ou inválida.")
    return state


class MySQLStorage:
    def __init__(self, settings: DatabaseSettings):
        self.settings = settings
        self._connection = None
        self._mutex = asyncio.Lock()

    async def __aenter__(self):
        for attempt, delay in enumerate(STARTUP_CONNECTION_DELAYS, 1):
            if delay:
                await asyncio.sleep(delay)
            try:
                await self._open()
            except Exception as error:
                if not connection_lost(error) or attempt == len(STARTUP_CONNECTION_DELAYS):
                    raise
                LOG.warning(
                    "MySQL indisponível na inicialização | host=%s:%s | tentativa=%d/%d | próxima em %s s | %s",
                    self.settings.host, self.settings.port, attempt, len(STARTUP_CONNECTION_DELAYS),
                    STARTUP_CONNECTION_DELAYS[attempt], error,
                )
            else:
                if attempt > 1:
                    LOG.info("Conexão inicial com o MySQL recuperada na tentativa %d.", attempt)
                return self

    async def _open(self):
        settings = self.settings
        try:
            self._connection = await connect(
                host=settings.host, port=settings.port, database=settings.database,
                user=settings.user, password=settings.password, autocommit=True,
                charset="utf8mb4", connection_timeout=8, read_timeout=20, write_timeout=20,
            )
        except socket.gaierror:
            raise MySQLHostUnresolved(
                f"Não foi possível resolver o host MySQL {settings.host}:{settings.port}. "
                "Confira o campo Host em Banco de dados → Visão geral → Conexão privada "
                "e a DATABASE_URL. Ative a VLAN no app, use o mesmo cluster do banco "
                "e faça rebuild após alterar as variáveis."
            ) from None
        try:
            await self._initialize()
        except BaseException:
            await self._drop_connection()
            raise

    async def __aexit__(self, *_):
        async with self._mutex:
            if self._connection is not None:
                connection, self._connection = self._connection, None
                await connection.close()

    async def _drop_connection(self):
        connection, self._connection = self._connection, None
        if connection is not None:
            await connection.shutdown()

    @asynccontextmanager
    async def _session(self, *, check=False):
        async with self._mutex:
            try:
                if check and self._connection is not None and not await self._connection.is_connected():
                    LOG.warning("Conexão MySQL indisponível. Abrindo uma nova sessão.")
                    await self._drop_connection()
                if self._connection is None:
                    await self._open()
                    LOG.info("Conexão MySQL restabelecida e bloqueio do bot adquirido.")
                yield self._connection
            except Exception as error:
                if connection_lost(error) and self._connection is not None:
                    LOG.warning("Conexão MySQL perdida durante operação. A sessão será reaberta.", exc_info=True)
                    await self._drop_connection()
                raise

    async def _initialize(self) -> None:
        # Same lock name as mysql-runtime.js for the private Discloud database.
        digest = hashlib.sha256(("/" + self.settings.database).encode()).hexdigest()
        async with await self._connection.cursor() as cursor:
            await cursor.execute("SELECT GET_LOCK(%s, 0)", ("gbrp:" + digest[:48],))
            if await cursor.fetchone() != (1,):
                raise RuntimeError("Já existe outra instância do GBRP neste banco.")
            for statement in SCHEMA:
                await cursor.execute(statement)
            await cursor.execute("SELECT payload FROM gbrp_estado WHERE id=1")
            row = await cursor.fetchone()
            if row:
                decode_state(row[0])
                return
            missing_snapshot = (
                f"Snapshot inicial ausente no banco {self.settings.database}. "
                "Execute o importador da pasta migration com o dados.json original e a mesma "
                "DATABASE_URL do bot. Depois da confirmação, reinicie o bot."
            )
            try:
                await cursor.execute(
                    "SELECT payload, sha256 FROM gbrp_v46_1_snapshot WHERE snapshot_id=1"
                )
            except ProgrammingError as error:
                if error.errno == errorcode.ER_NO_SUCH_TABLE:
                    raise RuntimeError(missing_snapshot) from None
                raise
            snapshot = await cursor.fetchone()
            if not snapshot:
                raise RuntimeError(missing_snapshot)
            if hashlib.sha256(snapshot[0]).digest() != snapshot[1]:
                raise RuntimeError("O hash do snapshot inicial não confere. Verifique o backup com o importador.")
            decode_state(snapshot[0])
            await cursor.execute("INSERT INTO gbrp_estado (id, payload) VALUES (1, %s)", (snapshot[0],))

    async def server_version(self) -> str:
        async with self._session(check=True) as connection, await connection.cursor() as cursor:
            await cursor.execute("SELECT VERSION()")
            (version,) = await cursor.fetchone()
            return str(version)

    async def read(self) -> State:
        for attempt in range(2):
            try:
                async with self._session() as connection, await connection.cursor() as cursor:
                    await cursor.execute("SELECT payload FROM gbrp_estado WHERE id=1")
                    row = await cursor.fetchone()
                    if not row:
                        raise RuntimeError("Estado do bot ausente no MySQL.")
                    return decode_state(row[0])
            except Exception as error:
                if attempt or not connection_lost(error):
                    raise

    async def update(
        self, mutate: Callable[[State], T], *, backup: str | None = None,
        attachments: dict[str, bytes | BinaryIO] | None = None,
    ) -> T:
        async with self._session(check=True) as connection:
            await connection.start_transaction()
            try:
                async with await connection.cursor() as cursor:
                    await cursor.execute("SELECT payload FROM gbrp_estado WHERE id=1 FOR UPDATE")
                    row = await cursor.fetchone()
                    if not row:
                        raise RuntimeError("Estado do bot ausente no MySQL.")
                    source = row[0]
                    state = decode_state(source)
                    value = mutate(state)
                    for key, content in (attachments or {}).items():
                        insert_sql = "INSERT INTO gbrp_anexos (id, payload) VALUES (%s, %s)"
                        if isinstance(content, bytes):
                            await cursor.execute(insert_sql, (key, content))
                        else:
                            content.seek(0)
                            index = 0
                            while chunk := content.read(ATTACHMENT_CHUNK):
                                await cursor.execute(insert_sql, (f"{key}:{index}", chunk))
                                index += 1
                    if backup:
                        await cursor.execute(
                            "INSERT INTO gbrp_backups (motivo, payload) VALUES (%s, %s)",
                            (backup, source),
                        )
                        await cursor.execute("SELECT id FROM gbrp_backups ORDER BY id DESC LIMIT 1 OFFSET 30")
                        old = await cursor.fetchone()
                        if old:
                            await cursor.execute("DELETE FROM gbrp_backups WHERE id<=%s", old)
                    payload = json.dumps(state, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                    await cursor.execute("UPDATE gbrp_estado SET payload=%s WHERE id=1", (payload.encode(),))
                await connection.commit()
                return value
            except BaseException as error:
                if not connection_lost(error):
                    try:
                        await connection.rollback()
                    except Exception:
                        LOG.exception("Falha no rollback do MySQL. Descartando a sessão.")
                        await self._drop_connection()
                raise

    async def save_attachment(self, key: str, payload: bytes) -> None:
        async with self._session(check=True) as connection, await connection.cursor() as cursor:
            await cursor.execute("INSERT INTO gbrp_anexos (id, payload) VALUES (%s, %s)", (key, payload))

    async def read_attachment(self, key: str) -> bytes | None:
        async with self._session(check=True) as connection, await connection.cursor() as cursor:
            await cursor.execute("SELECT payload FROM gbrp_anexos WHERE id=%s", (key,))
            row = await cursor.fetchone()
            return bytes(row[0]) if row else None

    async def copy_attachment_range(self, key: str, output: BinaryIO, start: int, end: int) -> bool:
        """Copy the byte interval [start, end) of an attachment stored in chunks."""
        if not 0 <= start < end:
            raise ValueError("Intervalo de bytes inválido.")
        async with self._session(check=True) as connection, await connection.cursor() as cursor:
            for index in range(start // ATTACHMENT_CHUNK, (end - 1) // ATTACHMENT_CHUNK + 1):
                await cursor.execute("SELECT payload FROM gbrp_anexos WHERE id=%s", (f"{key}:{index}",))
                row = await cursor.fetchone()
                offset = index * ATTACHMENT_CHUNK
                low = max(start - offset, 0)
                high = min(end - offset, ATTACHMENT_CHUNK)
                if not row or len(row[0]) < high:
                    return False
                output.write(row[0][low:high])
        return True

    async def remove_attachment(self, key: str) -> None:
        async with self._session(check=True) as connection, await connection.cursor() as cursor:
            await cursor.execute("DELETE FROM gbrp_anexos WHERE id=%s", (key,))
