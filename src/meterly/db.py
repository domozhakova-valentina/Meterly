from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from meterly.config import Settings


class Database:
    def __init__(self, settings: Settings) -> None:
        url = make_url(settings.database_url.get_secret_value())
        options = url.query.get("options", "")
        if not isinstance(options, str):
            raise ValueError("Expected one database connection options value")
        url = url.update_query_dict({"options": f"{options} -c statement_timeout=5000".strip()})
        self.engine: Engine = create_engine(
            url,
            isolation_level="READ COMMITTED",
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            pool_timeout=5,
            connect_args={"connect_timeout": 3},
            hide_parameters=True,
        )
        self.sessions = sessionmaker(self.engine, class_=Session, expire_on_commit=False)

    def close(self) -> None:
        self.engine.dispose()
