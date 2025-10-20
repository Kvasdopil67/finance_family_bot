from __future__ import annotations
from logging.config import fileConfig
from sqlalchemy import create_engine, pool
from alembic import context

import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))      # /app/alembic
PROJECT_DIR = os.path.dirname(BASE_DIR)                    # /app
if PROJECT_DIR not in sys.path:
    sys.path.insert(0, PROJECT_DIR)

from app.config import settings            # type: ignore
from app.db import Base                    # type: ignore
from app import models as _models          # noqa: F401

config = context.config

# Логи Alembic
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

def run_migrations_offline():
    url = settings.DATABASE_URL
    context.configure(
        url=url,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    engine = create_engine(settings.DATABASE_URL, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
