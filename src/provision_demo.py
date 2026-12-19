import json
import secrets
import subprocess
from pathlib import Path

from .roles import DEMO_ACCOUNTS

ROOT = Path(__file__).resolve().parents[1]
CREDENTIALS_FILE = ROOT / "demo_accounts.json"


def main() -> None:
    if CREDENTIALS_FILE.exists():
        credentials = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
    else:
        credentials = {
            username: secrets.token_hex(18) for username in DEMO_ACCOUNTS
        }
        CREDENTIALS_FILE.write_text(
            json.dumps(credentials, indent=2) + "\n", encoding="utf-8"
        )

    statements = [
        (ROOT / "sql" / "05_access_roles.sql").read_text(encoding="utf-8")
    ]
    for username, role in DEMO_ACCOUNTS.items():
        password = credentials[username]
        if not password or any(
            char not in "0123456789abcdef" for char in password
        ):
            raise ValueError("Некорректный файл учетных данных.")
        statements.extend(
            [
                f"CREATE USER IF NOT EXISTS '{username}'@'%' "
                f"IDENTIFIED BY '{password}';",
                f"ALTER USER '{username}'@'%' IDENTIFIED BY '{password}';",
                f"GRANT '{role}' TO '{username}'@'%';",
                f"SET DEFAULT ROLE '{role}' TO '{username}'@'%';",
            ]
        )
    command = [
        "docker",
        "compose",
        "exec",
        "-T",
        "mysql",
        "sh",
        "-c",
        'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql '
        "--default-character-set=utf8mb4 -uroot",
    ]
    result = subprocess.run(
        command,
        cwd=ROOT,
        input="\n".join(statements).encode("utf-8"),
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            "Не удалось настроить учебные роли и учетные записи."
        )
    print(f"Учебные учетные записи готовы: {CREDENTIALS_FILE}")


if __name__ == "__main__":
    main()
