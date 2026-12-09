"""Import a private backup from a Discloud app on the database VLAN."""

import argparse
import os
import sys
from pathlib import Path

from snapshot import SnapshotError, load_snapshot


def main() -> int:
    parser = argparse.ArgumentParser(description="Importa um backup integral do GBRP V46.1.")
    parser.add_argument("--arquivo", type=Path, default=Path(os.getenv("DADOS_JSON", "dados.json")))
    operation = parser.add_mutually_exclusive_group()
    operation.add_argument("--validar", action="store_true", help="Valida o arquivo sem usar o MySQL.")
    operation.add_argument("--verificar", action="store_true", help="Confere o arquivo com o MySQL, sem gravar.")
    args = parser.parse_args()

    try:
        snapshot = load_snapshot(args.arquivo)
        print(f"JSON válido: {snapshot.sections} seções, {len(snapshot.content)} bytes.")
        if args.validar:
            return 0

        from mysql.connector import Error
        from mysql_store import import_snapshot, verify_snapshot

        try:
            if args.verificar:
                verify_snapshot(snapshot)
                print("Backup conferido byte a byte com o MySQL.")
            elif import_snapshot(snapshot):
                print("Importação concluída e confirmada byte a byte no MySQL.")
            else:
                print("Backup idêntico já importado e confirmado byte a byte no MySQL.")
        except Error as error:
            print(f"Falha no MySQL (código {error.errno}). Confira rede, credenciais e permissões.", file=sys.stderr)
            return 1
    except SnapshotError as error:
        print(error, file=sys.stderr)
        return 1
    except OSError:
        print("Não foi possível ler o dados.json. Confira o arquivo e o caminho configurado.", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
