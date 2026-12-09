"""Preserve the V46.1 export in a dedicated InnoDB table."""

import os
import re
from ipaddress import IPv6Address
from urllib.parse import unquote, urlsplit

import mysql.connector
from mysql.connector import errorcode

from snapshot import Snapshot, SnapshotError


CREATE_TABLE = """
CREATE TABLE IF NOT EXISTS gbrp_v46_1_snapshot (
    snapshot_id TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    sha256 BINARY(32) NOT NULL,
    payload LONGBLOB NOT NULL,
    imported_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB
"""
READ_SNAPSHOT = "SELECT sha256, payload FROM gbrp_v46_1_snapshot WHERE snapshot_id = 1"
INSERT_SNAPSHOT = """
INSERT INTO gbrp_v46_1_snapshot (snapshot_id, sha256, payload) VALUES (1, %s, %s)
"""
INVALID_URL = (
    "Configure DATABASE_URL como mysql://USUARIO:SENHA@HOST:PORTA/BANCO, "
    "com caracteres especiais da senha codificados para URL."
)
HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?")
ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")


def connection_parameters(url: str) -> dict:
    try:
        parsed = urlsplit(url)
        host = parsed.hostname
        port = parsed.port if parsed.port is not None else 3306
        if (
            parsed.scheme != "mysql"
            or not host
            or not parsed.username
            or not parsed.password
            or not parsed.path.startswith("/")
            or any(char.isspace() for char in url)
            or any(char in url for char in "<>?#")
            or parsed.netloc.count("@") != 1
            or ESCAPE.search(url)
        ):
            raise ValueError

        if ":" in host:
            IPv6Address(host)
        elif not all(HOST.fullmatch(label) for label in host.rstrip(".").split(".")):
            raise ValueError

        database = unquote(parsed.path[1:], errors="strict")
        user = unquote(parsed.username, errors="strict")
        password = unquote(parsed.password, errors="strict")
        if not database or "/" in database or not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        raise SnapshotError(INVALID_URL) from None

    return {
        "host": host,
        "port": port,
        "user": user,
        "password": password,
        "database": database,
        "connection_timeout": 10,
        "read_timeout": 30,
        "write_timeout": 30,
        "autocommit": False,
    }


def connect():
    return mysql.connector.connect(**connection_parameters(os.getenv("DATABASE_URL", "")))


def check_match(row, snapshot: Snapshot) -> None:
    if row is None:
        raise SnapshotError("O backup esperado ainda não está no banco.")
    digest, content = row
    if digest != snapshot.digest or content != snapshot.content:
        raise SnapshotError(
            "Já existe um backup diferente na tabela de migração. "
            "A operação foi interrompida para preservar os dados gravados."
        )


def verify_snapshot(snapshot: Snapshot) -> None:
    with connect() as connection, connection.cursor() as cursor:
        cursor.execute(READ_SNAPSHOT)
        check_match(cursor.fetchone(), snapshot)


def import_snapshot(snapshot: Snapshot) -> bool:
    """Insert once. Return False if the same bytes were already imported."""
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(CREATE_TABLE)
            cursor.execute(
                """
                SELECT ENGINE FROM information_schema.TABLES
                WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'gbrp_v46_1_snapshot'
                """
            )
            if cursor.fetchone() != ("InnoDB",):
                raise SnapshotError("A tabela da migração precisa usar InnoDB.")

        try:
            with connection.cursor(prepared=True) as cursor:
                try:
                    cursor.execute(INSERT_SNAPSHOT, (snapshot.digest, snapshot.content))
                    inserted = True
                except mysql.connector.IntegrityError as error:
                    if error.errno != errorcode.ER_DUP_ENTRY:
                        raise
                    inserted = False
                cursor.execute(READ_SNAPSHOT + " FOR UPDATE")
                check_match(cursor.fetchone(), snapshot)
            connection.commit()
        except BaseException:
            connection.rollback()
            raise

    verify_snapshot(snapshot)
    return inserted
