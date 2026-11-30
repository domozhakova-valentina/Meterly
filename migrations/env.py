from alembic import context
from sqlalchemy import create_engine, pool

from meterly.config import Settings
from meterly.models import Base

target_metadata = Base.metadata


def run_migrations() -> None:
    # URL is read directly, never interpolated through ConfigParser or logged.
    settings = Settings()
    url = settings.database_url.get_secret_value()
    if context.is_offline_mode():
        context.configure(
            url=url,
            target_metadata=target_metadata,
            literal_binds=True,
            dialect_opts={"paramstyle": "named"},
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()
        return
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            context.configure(
                connection=connection, target_metadata=target_metadata, compare_type=True
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
