from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import Engine, text

from meterly.errors import unavailable


def check_readiness(engine: Engine, alembic_config: Path) -> None:
    expected = set(ScriptDirectory.from_config(Config(str(alembic_config))).get_heads())
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        current = set(MigrationContext.configure(connection).get_current_heads())
        if not expected or current != expected:
            raise unavailable()
