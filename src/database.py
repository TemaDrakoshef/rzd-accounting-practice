import os
from dataclasses import dataclass

from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine

from .roles import Role, resolve_role


@dataclass
class Session:
    engine: Engine
    account: str
    role: Role

    def close(self) -> None:
        self.engine.dispose()


def login(username: str, password: str) -> Session:
    url = URL.create(
        "mysql+pymysql",
        username=username,
        password=password,
        host=os.getenv("RZD_DB_HOST", "127.0.0.1"),
        port=int(os.getenv("RZD_DB_PORT", "3307")),
        database=os.getenv("RZD_DB_NAME", "rzd_training"),
        query={"charset": "utf8mb4"},
    )
    engine = create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        with engine.connect() as connection:
            identity = connection.execute(
                text("SELECT CURRENT_USER(), CURRENT_ROLE()")
            ).one()
        role = resolve_role(identity[1])
        return Session(engine, identity[0].split("@", 1)[0], role)
    except Exception:
        engine.dispose()
        raise
