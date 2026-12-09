import socket
import unittest
from unittest.mock import AsyncMock, call, patch

from mysql.connector import OperationalError, ProgrammingError

from python_bot.config import DatabaseSettings
from python_bot.storage import MySQLStorage


class StorageStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_dns_failure_identifies_host_without_leaking_credentials(self):
        settings = DatabaseSettings("mysql-test.discloud", 3306, "zebra", "bot", "secret-test-password")
        failure = socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        connection = AsyncMock(side_effect=failure)
        storage = MySQLStorage(settings)
        with (
            patch("python_bot.storage.connect", connection),
            patch("python_bot.storage.asyncio.sleep", AsyncMock()) as sleep,
            patch.object(storage, "_initialize", AsyncMock()) as initialize,
            self.assertLogs("python_bot.storage", level="WARNING"),
        ):
            with self.assertRaisesRegex(RuntimeError, r"mysql-test\.discloud:3306") as raised:
                async with storage:
                    self.fail("Opened storage without a connection")
            self.assertNotIn(settings.password, str(raised.exception))
            self.assertIn("VLAN", str(raised.exception))
            initialize.assert_not_awaited()
        self.assertEqual(connection.await_count, 5)
        self.assertEqual(sleep.await_args_list, [call(1), call(3), call(8), call(15)])

    async def test_startup_succeeds_when_private_dns_recovers(self):
        storage = MySQLStorage(DatabaseSettings("mysql-test.discloud", 3306, "zebra", "bot", "password"))
        live_connection = AsyncMock()
        unavailable = socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        connect = AsyncMock(side_effect=[unavailable, unavailable, live_connection])
        with (
            patch("python_bot.storage.connect", connect),
            patch("python_bot.storage.asyncio.sleep", AsyncMock()) as sleep,
            patch.object(storage, "_initialize", AsyncMock()) as initialize,
            self.assertLogs("python_bot.storage", level="INFO") as logs,
        ):
            async with storage:
                initialize.assert_awaited_once()
                self.assertIs(storage._connection, live_connection)
        self.assertEqual(sleep.await_args_list, [call(1), call(3)])
        self.assertIn("recuperada na tentativa 3", logs.output[-1])
        live_connection.close.assert_awaited_once()

    async def test_startup_does_not_retry_access_denied(self):
        storage = MySQLStorage(DatabaseSettings("localhost", 3306, "test", "bot", "password"))
        with (
            patch("python_bot.storage.connect", AsyncMock(side_effect=ProgrammingError(errno=1045))) as connect,
            patch("python_bot.storage.asyncio.sleep", AsyncMock()) as sleep,
            self.assertRaises(ProgrammingError),
        ):
            async with storage:
                self.fail("Opened storage with invalid credentials")
        connect.assert_awaited_once()
        sleep.assert_not_awaited()

    async def test_lost_read_reopens_session_and_reacquires_bot_lock(self):
        storage = MySQLStorage(DatabaseSettings("localhost", 3306, "test", "bot", "password"))
        old, current = AsyncMock(), AsyncMock()
        old.cursor.return_value.__aenter__.return_value.execute.side_effect = OperationalError(errno=2055)
        current.cursor.return_value.__aenter__.return_value.fetchone.return_value = (b'{"rgs":{}}',)
        storage._connection = old
        with patch("python_bot.storage.connect", AsyncMock(return_value=current)), patch.object(
            storage, "_initialize", AsyncMock()
        ) as initialize, self.assertLogs("python_bot.storage", level="WARNING"):
            self.assertEqual(await storage.read(), {"rgs": {}})
        old.shutdown.assert_awaited_once()
        initialize.assert_awaited_once()

    async def test_lost_commit_does_not_repeat_transaction(self):
        storage = MySQLStorage(DatabaseSettings("localhost", 3306, "test", "bot", "password"))
        connection = AsyncMock()
        connection.cursor.return_value.__aenter__.return_value.fetchone.return_value = (b'{"rgs":{}}',)
        connection.commit.side_effect = OperationalError(errno=2013)
        storage._connection = connection
        with patch("python_bot.storage.connect", AsyncMock()) as connect, self.assertLogs(
            "python_bot.storage", level="WARNING"
        ), self.assertRaises(OperationalError):
            await storage.update(lambda state: state.update(ssu={"estado": "on"}))
        connection.commit.assert_awaited_once()
        connection.shutdown.assert_awaited_once()
        connect.assert_not_awaited()
