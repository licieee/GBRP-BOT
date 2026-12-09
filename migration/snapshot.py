"""Read a complete V46.1 export without rewriting it."""

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path


class SnapshotError(Exception):
    pass


def unique_keys(items):
    result = {}
    for key, value in items:
        if key in result:
            raise SnapshotError("O JSON contém chaves duplicadas.")
        result[key] = value
    return result


def reject_constant(_):
    raise SnapshotError("O JSON contém um número não padronizado.")


@dataclass(frozen=True)
class Snapshot:
    content: bytes
    digest: bytes
    sections: int


def load_snapshot(path: Path) -> Snapshot:
    content = path.read_bytes()
    try:
        data = json.loads(
            content.decode("utf-8-sig"),
            object_pairs_hook=unique_keys,
            parse_float=Decimal,
            parse_constant=reject_constant,
        )
    except (UnicodeError, ValueError, RecursionError) as error:
        raise SnapshotError("O arquivo precisa ser um objeto JSON válido em UTF-8.") from error

    if not isinstance(data, dict) or not data:
        raise SnapshotError("A raiz do backup precisa ser um objeto JSON não vazio.")
    return Snapshot(content, hashlib.sha256(content).digest(), len(data))
