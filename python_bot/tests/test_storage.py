import socket
import unittest
from unittest.mock import AsyncMock, patch

from python_bot.config import DatabaseSettings
from python_bot.storage import MySQLStorage


class StorageStartupTests(unittest.IsolatedAsyncioTestCase):
    async def test_dns_failure_identifies_host_without_leaking_credentials(self):
        settings = DatabaseSettings("mysql-test.discloud", 3306, "zebra", "bot", "secret-test-password")
        failure = socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        connection = AsyncMock(side_effect=failure)
        storage = MySQLStorage(settings)
        with patch("python_bot.storage.connect", connection), patch.object(
            storage, "_initialize", AsyncMock()
        ) as initialize:
            with self.assertRaisesRegex(RuntimeError, r"mysql-test\.discloud:3306") as raised:
                async with storage:
                    self.fail("Opened storage without a connection")
            self.assertNotIn(settings.password, str(raised.exception))
            self.assertIn("VLAN", str(raised.exception))
            initialize.assert_not_awaited()
